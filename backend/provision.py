"""Utility-admin CLI. Use only after independently verifying account ownership."""
import argparse
import getpass
import secrets
from backend.app.main import repository
from backend.app.security import db, init_db, password_hash

def main():
    parser=argparse.ArgumentParser(description='Provision an identity or link an independently verified meter.')
    parser.add_argument('--email',required=True)
    parser.add_argument('--name')
    parser.add_argument('--phone')
    parser.add_argument('--role',choices=['consumer','operator','admin'],default='consumer')
    parser.add_argument('--meter')
    parser.add_argument('--link-existing',action='store_true')
    args=parser.parse_args()
    init_db()
    if args.meter and not repository().profile(args.meter):parser.error('Meter does not exist in the configured data source.')
    if args.link_existing:
        if not args.meter:parser.error('--meter is required to link an existing account.')
        with db() as c:
            changed=c.execute('UPDATE users SET meter=? WHERE email=? AND role=?',(args.meter,args.email.lower(),'consumer')).rowcount
        if not changed:parser.error('No matching consumer account.')
        print('Verified meter linked.')
        return
    if not args.name or not args.phone:parser.error('--name and --phone are required for a new identity.')
    password=getpass.getpass('New password (10+ characters): ')
    if len(password)<10 or password!=getpass.getpass('Confirm password: '):parser.error('Passwords must match and contain at least 10 characters.')
    with db() as c:
        c.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?,?)',(secrets.token_hex(12),args.name,args.email.lower(),args.phone,password_hash(password),args.role,args.meter,1))
    print('Identity provisioned. Do not share passwords through logs or source control.')

if __name__=='__main__':main()
