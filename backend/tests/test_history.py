from datetime import datetime, timezone
from unittest.mock import Mock
import httpx
import pytest
from collect_history import GitHub, make_label

ISSUE = {'created_at':'2026-01-01T00:00:00Z','user':{'id':1,'type':'User'}}
NOW = datetime(2026,2,1,tzinfo=timezone.utc)

def comment(date='2026-01-08T00:00:00Z', assoc='MEMBER', uid=2, kind='User'):
    return {'created_at':date,'author_association':assoc,'user':{'id':uid,'type':kind}}

def test_exact_deadline():
    assert make_label(ISSUE,[comment()],NOW)[0] is True

def test_late_response():
    assert make_label(ISSUE,[comment('2026-01-08T00:00:01Z')],NOW)[0] is False

def test_self_bot_and_external_not_counted():
    assert make_label(ISSUE,[comment(uid=1),comment(kind='Bot'),comment(assoc='NONE')],NOW) == (False,None)

def test_no_comments():
    assert make_label(ISSUE,[],NOW) == (False,None)

def test_recent_issue():
    with pytest.raises(ValueError):
        make_label(ISSUE,[],datetime(2026,1,3,tzinfo=timezone.utc))

def test_earliest_team_reply():
    assert make_label(ISSUE,[comment(),comment('2026-01-02T00:00:00Z')],NOW)[1].day == 2

def test_paginated_comments():
    client=Mock()
    client.get.side_effect=[httpx.Response(200,request=httpx.Request('GET','https://api.github.com/test'),json=[{'id':1}],headers={'Link':'<https://api.github.com/next>; rel="next"'}),httpx.Response(200,request=httpx.Request('GET','https://api.github.com/test'),json=[{'id':2}])]
    assert GitHub(client).comments('owner/repo',1) == [{'id':1},{'id':2}]

def test_rate_limit():
    client=Mock()
    client.get.return_value=httpx.Response(429)
    with pytest.raises(RuntimeError,match='rate limit'):
        GitHub(client).comments('owner/repo',1)
