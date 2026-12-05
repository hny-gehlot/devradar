import pandas as pd
import pytest
from train_model import prepare, features, split_data, train, TARGET


def sample():
    return pd.DataFrame({'github_id':range(480), 'repository':['a/a','b/b','a/a','b/b']*120,
      'created_at':pd.date_range('2026-01-01',periods=480,freq='8h',tz='UTC'),
      TARGET:[True,True,False,False,True,False]*80, 'first_team_response_at':'unused','stars':100})


def test_features_exclude_future():
    assert list(features(sample()).columns)==['repository','weekday','hour']


def test_chronological_gap():
    tr,va,te,re = split_data(prepare(sample()))
    gap=pd.Timedelta(days=7)
    assert tr.created_at.max()+gap < va.created_at.min()
    assert va.created_at.max()+gap < te.created_at.min()
    assert re.created_at.max()+gap < te.created_at.min()
    assert set(tr.github_id).isdisjoint(te.github_id)


def test_duplicate_rejected():
    df=sample()
    df.loc[1,'github_id']=0
    with pytest.raises(ValueError,match='Duplicate'):
        prepare(df)


def test_training_and_unseen_repo():
    model,report=train(sample())
    assert report['selected_model'] in report['validation_metrics']
    assert 0<=report['test_metrics']['brier_score']<=1
    x=sample().iloc[:1].copy()
    x['repository']='unknown/repo'
    assert model.predict_proba(features(x)).shape==(1,2)


def test_too_few_rows():
    with pytest.raises(ValueError,match='100'):
        split_data(prepare(sample().iloc[:20]))
