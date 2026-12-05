"""Train an experimental issue-creation-time response predictor."""
import json
import os
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, brier_score_loss, confusion_matrix, f1_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'artifacts'
FEATURES = ['repository', 'weekday', 'hour']
TARGET = 'response_within_7d'


def load_data():
    import psycopg
    with psycopg.connect(os.environ.get('DATABASE_URL', 'dbname=devradar')) as conn:
        rows = conn.execute('''SELECT i.github_id, r.full_name, i.created_at,
            i.response_within_7d FROM issues i JOIN repositories r
            ON r.github_id = i.repository_id
            WHERE i.collected_at >= i.created_at + interval '7 days'
            ORDER BY i.created_at, i.github_id''').fetchall()
    return pd.DataFrame(rows, columns=['github_id', 'repository', 'created_at', TARGET])


def prepare(df):
    df = df.copy()
    df['created_at'] = pd.to_datetime(df['created_at'], utc=True, errors='raise')
    if df[['github_id','repository','created_at',TARGET]].isna().any().any():
        raise ValueError('Missing required data')
    if df.github_id.duplicated().any():
        raise ValueError('Duplicate issue IDs')
    if not df[TARGET].isin([True, False, 0, 1]).all():
        raise ValueError('Invalid target')
    df[TARGET] = df[TARGET].astype(int)
    return df.sort_values(['created_at', 'github_id']).reset_index(drop=True)


def features(df):
    dt = pd.to_datetime(df['created_at'], utc=True)
    return pd.DataFrame({'repository': df['repository'].str.lower(),
                         'weekday': dt.dt.day_of_week.astype(str),
                         'hour': (dt.dt.hour // 6).astype(str)}, index=df.index)


def split_data(df):
    # Keep all equal timestamps on the same side; allow 7 days for labels to mature.
    if len(df) < 100:
        raise ValueError('Need at least 100 records for this experimental split')
    v = df.iloc[int(len(df)*.6)].created_at
    t = df.iloc[int(len(df)*.8)].created_at
    gap = pd.Timedelta(days=7)
    train = df[df.created_at < v-gap]
    val = df[(df.created_at >= v) & (df.created_at < t-gap)]
    test = df[df.created_at >= t]
    refit = df[df.created_at < t-gap]
    for name, part in [('train',train),('validation',val),('test',test),('refit',refit)]:
        if len(part)<20 or part[TARGET].nunique()!=2:
            raise ValueError(f'{name} needs at least 20 records and both classes; collect more historical data')
    return train,val,test,refit


def models():
    def pipe(cols, model):
        return Pipeline([('encode',ColumnTransformer([('categories',OneHotEncoder(handle_unknown='ignore'),cols)])),('model',model)])
    return {'prior_baseline':pipe(['repository'],DummyClassifier(strategy='prior')),
            'repository_logistic':pipe(['repository'],LogisticRegression(max_iter=1000)),
            'logistic_regression':pipe(FEATURES,LogisticRegression(max_iter=1000)),
            'random_forest':pipe(FEATURES,RandomForestClassifier(n_estimators=200,min_samples_leaf=10,random_state=42,n_jobs=-1))}


def metrics(model, df):
    y = df[TARGET]
    p = model.predict_proba(features(df))[:,1]
    predicted = (p>=.5).astype(int)
    return {'n':len(df),'positive_rate':float(y.mean()),'accuracy':float(accuracy_score(y,predicted)),
            'f1':float(f1_score(y,predicted,zero_division=0)), 'roc_auc':float(roc_auc_score(y,p)),
            'average_precision':float(average_precision_score(y,p)), 'brier_score':float(brier_score_loss(y,p)),
            'confusion_matrix':confusion_matrix(y,predicted,labels=[0,1]).tolist()}


def describe(df):
    return {'n':len(df),'start_utc':df.created_at.min().isoformat(),'end_utc':df.created_at.max().isoformat(),'positive_rate':float(df[TARGET].mean())}


def train(df):
    df = prepare(df)
    train_set,val,test,refit = split_data(df)
    candidates = models()
    scores = {}
    for name,model in candidates.items():
        model.fit(features(train_set),train_set[TARGET])
        scores[name] = metrics(model,val)
    # Choose by validation probability error, never by test score. Ties favor simpler models.
    selected = min(scores,key=lambda n:scores[n]['brier_score'])
    final = models()[selected].fit(features(refit),refit[TARGET])
    baseline = models()['prior_baseline'].fit(features(refit),refit[TARGET])
    report = {'dataset':describe(df),'splits':{'train':describe(train_set),'validation':describe(val),'refit':describe(refit),'test':describe(test)},
              'repository_counts':{str(k):int(v) for k,v in df.repository.value_counts().items()},
              'validation_metrics':scores,'selected_model':selected,'test_metrics':metrics(final,test),
              'test_prior_baseline':metrics(baseline,test),'features':FEATURES,
              'known_repositories':sorted(refit.repository.str.lower().unique().tolist()),
              'limitations':['Selected repositories only; recent-first historical sampling.', 'Team association at collection time is a proxy for historical maintainer status.', 'Predicts from creation, not remaining wait for already-open issues.', 'Small observational dataset; probabilities not independently calibrated.']}
    return final,report


def main():
    model,report = train(load_data())
    OUT.mkdir(exist_ok=True)
    joblib.dump({'model':model,'report':report},OUT/'response_model.joblib')
    (OUT/'metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    print(f'Artifacts saved in {OUT}')


if __name__=='__main__':
    main()
