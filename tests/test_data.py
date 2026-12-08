"""All rows in these tests are fictional fixtures, never market observations."""
import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from iv_arb.data.audit import run_audit
from iv_arb.data.storage import register
from iv_arb.data.validation import validate, validate_relations, SCHEMAS
from iv_arb.data.upstox import fetch

T = '2025-01-06T04:00:00Z'
PROV = {'source':'fictional-test', 'permission':'synthetic unit fixture only',
        'timestamp_convention':'explicit UTC; bars start timestamp', 'volume_semantics':'per bar'}


def master():
    return pd.DataFrame([dict(instrument_id='N-CE', underlying='NIFTY', type='CE', strike=24000,
        expiry_ts='2025-01-30T10:00:00Z', listed_ts='2024-12-01T00:00:00Z', lot_size=25,
        tick_size=0.05, effective_from='2024-12-01T00:00:00Z', effective_to='2025-01-31T00:00:00Z', source='fictional-test')])


def sessions():
    return pd.DataFrame([dict(session_date='2025-01-06', open_ts='2025-01-06T03:45:00Z',
        close_ts='2025-01-06T10:00:00Z', session_type='fictional_regular', source='fictional-test')])


def quote():
    return dict(ts=T, available_ts=T, instrument_id='N-CE', bid=100, ask=101,
                bid_size=25, ask_size=25, last=100.5, source='fictional-test')


@pytest.mark.parametrize('field,value,reason', [
    ('ts', '2025-01-06 04:00:00', 'invalid_or_naive_time:ts'),
    ('ask', 99, 'crossed_quote'), ('ask', 200, 'wide_quote'),
    ('bid', float('inf'), 'nonfinite:bid'), ('bid_size', -1, 'negative:bid_size'),
    ('bid_size', 0, 'zero_depth'), ('bid', 0, 'zero_quote'),
    ('available_ts', '2025-01-06T03:59:59Z', 'available_before_observation'),
])
def test_quote_rejections(field, value, reason):
    row=quote(); row[field]=value
    assert reason in validate('option_quotes', pd.DataFrame([row])).quality_reasons.iloc[0]


def test_duplicate_and_unsorted():
    row=quote()
    duplicate=validate('option_quotes', pd.DataFrame([row,row]))
    assert duplicate.quality_reasons.str.contains('duplicate_key').all()
    earlier={**row,'ts':'2025-01-06T03:59:00Z'}
    assert 'out_of_order' in validate('option_quotes',pd.DataFrame([row,earlier])).quality_reasons.iloc[1]


def test_missing_schema():
    with pytest.raises(ValueError, match='missing columns'):
        validate('option_quotes',pd.DataFrame([{'ts':T}]))


def test_master_and_relations():
    m=validate('contracts',master()); s=validate('sessions',sessions())
    q=validate('option_quotes',pd.DataFrame([quote()]))
    assert validate_relations('option_quotes',q,m,s).quality_reasons.eq('').all()
    assert 'historical_contract' in validate_relations('option_quotes',q,m.iloc[:0],s).quality_reasons.iloc[0]
    assert 'missing_session' in validate_relations('option_quotes',q,m,s.iloc[:0]).quality_reasons.iloc[0]
    assert 'overlapping_contract_intervals' in validate('contracts',pd.concat([master(),master()])).quality_reasons.iloc[0]
    bad=master().astype({'lot_size':float}); bad.loc[0,'lot_size']=2.5
    assert 'invalid_lot_size' in validate('contracts',bad).quality_reasons.iloc[0]


def test_bars():
    row=dict(bar_start=T,bar_end='2025-01-06T04:01:00Z',available_ts='2025-01-06T04:01:00Z',
        instrument_id='N-CE',open=100,high=102,low=99,close=101,volume=10,source='fictional-test')
    assert validate('option_bars',pd.DataFrame([row])).quality_reasons.iloc[0]==''
    row['high']=98
    assert 'invalid_ohlc' in validate('option_bars',pd.DataFrame([row])).quality_reasons.iloc[0]


def store(tmp_path, table, df):
    file=tmp_path/f'{table}.csv'; df.to_csv(file,index=False)
    return register(tmp_path/'data',table,file,PROV)


def config():
    return yaml.safe_load(Path('config/baseline.yaml').read_bytes())


def test_import_idempotent_integrity_and_permission(tmp_path):
    path=tmp_path/'q.csv'; pd.DataFrame([quote()]).to_csv(path,index=False)
    with pytest.raises(ValueError,match='Provenance'):
        register(tmp_path/'data','option_quotes',path,{'source':'fictional-test'})
    record=register(tmp_path/'data','option_quotes',path,PROV)
    assert record==register(tmp_path/'data','option_quotes',path,PROV)
    data=json.loads(record.read_text())
    (tmp_path/'data/raw'/f"{data['sha256']}.csv").write_text('tampered')
    with pytest.raises(ValueError,match='checksum'):
        run_audit(config(),b'config',tmp_path/'data',tmp_path/'audit')


def test_empty_no_market_claims(tmp_path):
    report=run_audit(config(),b'config',tmp_path/'data',tmp_path/'audit')
    assert report['status']=='BLOCKED'
    assert report['market_claims_allowed'] is False
    assert len(report['missing_tables'])==len(SCHEMAS)
    with pytest.raises(FileExistsError):
        run_audit(config(),b'config',tmp_path/'data',tmp_path/'audit')


def test_coverage_no_future_or_cross_session_fill(tmp_path):
    store(tmp_path,'contracts',master()); store(tmp_path,'sessions',sessions())
    # At 04:00 the quote is not yet available. At 04:05 it is stale.
    row={**quote(),'available_ts':'2025-01-06T04:00:01Z'}
    store(tmp_path,'option_quotes',pd.DataFrame([row]))
    report=run_audit(config(),b'config',tmp_path/'data',tmp_path/'audit')
    df=pd.read_csv(tmp_path/'audit/missingness.csv')
    row=df[df.table=='option_quotes'].iloc[0]
    assert row.fresh==0
    assert row.stale>0 and row.absent>0
    # The second session has no quotes: never inherit the first session.
    s=sessions(); extra=s.iloc[0].astype(str).str.replace('2025-01-06','2025-01-07')
    store(tmp_path,'sessions',pd.DataFrame([extra]))
    run_audit(config(),b'config',tmp_path/'data',tmp_path/'audit2')
    df=pd.read_csv(tmp_path/'audit2/missingness.csv')
    assert (df[df.session_date=='2025-01-07'].fresh==0).all()
    assert (df[df.session_date=='2025-01-07'].stale==0).all()


def test_fetch_missing_token_no_request(tmp_path,monkeypatch):
    monkeypatch.delenv('UPSTOX_ACCESS_TOKEN',raising=False)
    with pytest.raises(ValueError,match='no request made'):
        fetch(tmp_path,'candles','NSE_FO|fixture','2025-01-06')


def test_parquet_import_and_bad_schema_are_preserved(tmp_path):
    p=tmp_path/'fixture.parquet'; master().to_parquet(p,index=False)
    register(tmp_path/'data','contracts',p,PROV)
    q=pd.DataFrame([quote()]).drop(columns='ask')
    store(tmp_path,'option_quotes',q)
    report=run_audit(config(),b'config',tmp_path/'data',tmp_path/'audit')
    assert report['errors']
    rejected=pd.read_csv(tmp_path/'audit/option_quotes_rejected.csv')
    assert len(rejected)==1 and 'missing:ask' in rejected.quality_reasons.iloc[0]


def test_provenance_source_mismatch_fails_closed(tmp_path):
    q=pd.DataFrame([{**quote(),'source':'not-the-declared-source'}])
    store(tmp_path,'option_quotes',q)
    report=run_audit(config(),b'config',tmp_path/'data',tmp_path/'audit')
    assert report['errors']
    assert pd.read_parquet(tmp_path/'audit/option_quotes_accepted.parquet').empty


def test_provider_chunk_resume_and_hash(tmp_path,monkeypatch):
    from iv_arb.data import upstox
    monkeypatch.setenv('UPSTOX_ACCESS_TOKEN','fictional-test-token')
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def read(self): return b'{"status":"success","data":{"candles":[]}}'
    class Opener:
        calls=0
        def open(self,request,timeout):
            self.calls+=1
            assert request.full_url.startswith('https://api.upstox.com/v2/expired-instruments/')
            return Response()
    opener=Opener()
    monkeypatch.setattr(upstox,'build_opener',lambda *args:opener)
    record=fetch(tmp_path,'candles','NSE_FO|fictional','2025-01-06')
    assert fetch(tmp_path,'candles','NSE_FO|fictional','2025-01-06')==record
    assert opener.calls==1
    assert 'fictional-test-token' not in record.read_text()
    data=json.loads(record.read_text())
    (tmp_path/'provider_raw'/f"{data['sha256']}.json").write_text('tampered')
    with pytest.raises(ValueError,match='checksum'):
        fetch(tmp_path,'candles','NSE_FO|fictional','2025-01-06')
