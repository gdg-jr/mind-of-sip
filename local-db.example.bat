rem Copy this file to local-db.bat and edit it. local-db.bat is never committed to git (it holds a password).
rem Format: mysql+pymysql://USER:PASSWORD@127.0.0.1:PORT/DATABASE
rem Use letters and digits in the password (a symbol such as @ or % would have to be written in a special way inside this address).
set SIP_DB_URL=mysql+pymysql://sip_test:CHANGE_ME@127.0.0.1:1515/sip_test
