"""Serve locally trained DevRadar model artifacts; no GitHub requests needed."""
from datetime import datetime, timezone
from pathlib import Path
import logging

import joblib
import pandas as pd
from fastapi import APIRouter, HTTPException
from train_model import features

router = APIRouter()
ARTIFACT = Path(__file__).resolve().parent / 'artifacts' / 'response_model.joblib'
logger = logging.getLogger(__name__)

@router.get('/api/response-insights')
def response_insights():
    if not ARTIFACT.is_file():
        raise HTTPException(503, 'Train the response model locally before opening insights.')
    now = datetime.now(timezone.utc)
    try:
        # Only load the trusted artifact created by our local training script.
        bundle = joblib.load(ARTIFACT)
        model, report = bundle['model'], bundle['report']
        repos = report['known_repositories']
        if not repos:
            raise ValueError('No supported repositories')
        rows = pd.DataFrame({'repository': repos, 'created_at': [now] * len(repos)})
        scores = model.predict_proba(features(rows))[:, list(model.classes_).index(1)]
        predictions = [{'repository': repo, 'probability': float(score)} for repo, score in zip(repos, scores)]
        return {'as_of': now.isoformat(), 'selected_model': report['selected_model'],
                'dataset': report['dataset'], 'test_metrics': report['test_metrics'],
                'baseline': report['test_prior_baseline'], 'validation_metrics': report['validation_metrics'],
                'predictions': sorted(predictions, key=lambda x: -x['probability']),
                'limitations': report['limitations']}
    except Exception as exc:
        logger.exception('Unable to read or score local model')
        raise HTTPException(503, 'Model artifact unavailable or incompatible. Retrain locally.') from exc
