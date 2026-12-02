"""Run locally on the trusted server. No administrator can self-enroll via HTTP."""
import argparse
import server as s
p=argparse.ArgumentParser();p.add_argument('action',choices=['grant','revoke']);p.add_argument('user_id');args=p.parse_args()
with s.db() as c:
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT username FROM users WHERE id=?',(args.user_id,)).fetchone()
    if not row:raise SystemExit('Unknown account ID')
    if args.action=='grant':
        if c.execute('SELECT 1 FROM account_flags WHERE user_id=? AND suspended=1',(args.user_id,)).fetchone():raise SystemExit('Suspended account')
        c.execute('INSERT OR IGNORE INTO administrators VALUES(?)',(args.user_id,))
    else:c.execute('DELETE FROM administrators WHERE user_id=?',(args.user_id,))
    c.execute('INSERT INTO audit VALUES(?,?,?,?,?)',(s.uid(),'local-operator','admin_'+args.action,args.user_id,s.now()))
print(args.action,'administrator:',row[0])
