"""Create the initial administrator interactively; never creates sample records."""
import getpass
from app import db, pw_hash

def main():
    with db() as c:
        if c.execute('SELECT 1 FROM managers WHERE role=?',('admin',)).fetchone():
            print('Administrator already exists. Existing database is preserved.')
            return
    print('TourFlow: create your administrator account')
    name=input('Full name: ').strip()
    email=input('Email: ').strip().lower()
    if len(name)<2 or '@' not in email or any(x.isspace() for x in email): raise SystemExit('Invalid name or email. Restart setup.')
    password=getpass.getpass('Password (at least 12 characters): ')
    if len(password)<12 or len(password)>128 or password != getpass.getpass('Repeat password: '): raise SystemExit('Password mismatch or invalid length. Restart setup.')
    with db() as c:
        if c.execute('SELECT 1 FROM managers WHERE role=?',('admin',)).fetchone(): return
        c.execute('INSERT INTO managers(name,email,password_hash,role) VALUES(?,?,?,?)',(name,email,pw_hash(password),'admin'))
    print('Administrator created.')
if __name__=='__main__': main()
