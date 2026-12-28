"""Step 31: load historical day-28 XGBoost scores into local PostgreSQL."""
from pathlib import Path
import json
import pandas as pd
import psycopg
from dotenv import dotenv_values
from xgboost import XGBClassifier

root = Path(__file__).resolve().parent
keys = ['id_student','code_module','code_presentation']

def prepare():
    report = json.loads((root/'risk_test_metrics.json').read_text())
    cols = report['features']
    df = pd.read_csv(root/'features.csv',usecols=keys+cols+['split'])
    if df.isna().any().any() or df.duplicated(keys).any():
        raise ValueError('Missing inputs or duplicate enrolments')
    if df.split.value_counts().to_dict() != {'train':report['train_rows'],'test':report['test_rows']}:
        raise ValueError('Split counts differ from saved model report')
    model = XGBClassifier()
    model.load_model(root/'risk_model.ubj')
    cutoff = float(model.get_booster().attr('alert_cutoff'))
    if cutoff != report['cutoff']:
        raise ValueError('Cutoff mismatch')
    df['score'] = model.predict_proba(df[cols])[:,1].astype(float)
    df['cutoff'] = cutoff
    df['flagged'] = df.score > cutoff
    if int(df.loc[df.split=='test','flagged'].sum()) != report['alerts']:
        raise ValueError('Test alert count differs from the saved report')
    return df[keys+['split','score','cutoff','flagged']]

def upload(db,df):
    with db.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS public.student_risk_day28 (
            id_student bigint, code_module text, code_presentation text,
            split text NOT NULL CHECK (split IN ('train','test')),
            score double precision NOT NULL CHECK(score BETWEEN 0 AND 1),
            cutoff double precision NOT NULL CHECK(cutoff BETWEEN 0 AND 1),
            flagged boolean NOT NULL CHECK(flagged = (score > cutoff)),
            PRIMARY KEY(id_student,code_module,code_presentation))""")
        cur.execute('CREATE TEMP TABLE stage_risk (LIKE public.student_risk_day28) ON COMMIT DROP')
        with cur.copy('COPY stage_risk (id_student,code_module,code_presentation,split,score,cutoff,flagged) FROM STDIN') as copy:
            for row in df.itertuples(index=False,name=None):
                copy.write_row(row)
        cur.execute("""INSERT INTO public.student_risk_day28
            (id_student,code_module,code_presentation,split,score,cutoff,flagged)
            SELECT id_student,code_module,code_presentation,split,score,cutoff,flagged FROM stage_risk
            ON CONFLICT (id_student,code_module,code_presentation) DO UPDATE SET
            split=excluded.split, score=excluded.score, cutoff=excluded.cutoff, flagged=excluded.flagged""")
        cur.execute("""SELECT count(*),count(*) FILTER(WHERE split='test' AND flagged)
                       FROM public.student_risk_day28""")
        counts = cur.fetchone()
        if counts != (len(df),int((df.flagged & (df.split=='test')).sum())):
            raise ValueError('Database count mismatch. Rolling back without deleting existing records.')
        return counts

if __name__=='__main__':
    env = dotenv_values(root.parent/'.env')
    cfg = {k:env.get('DB_'+v) for k,v in zip(['host','port','dbname','user','password'],['HOST','PORT','NAME','USER','PASSWORD'])}
    if not all(cfg.values()) or cfg['dbname']!='studenttwin360':
        raise ValueError('Check DB settings in StudentTwin360/.env. Expected database studenttwin360.')
    df = prepare()
    print('Enrolments checked:',len(df))
    with psycopg.connect(**cfg,connect_timeout=8) as db:
        total,alerts = upload(db,df)
    print('PostgreSQL import complete')
    print('Saved enrolments:',total)
    print('Test alerts:',alerts)
