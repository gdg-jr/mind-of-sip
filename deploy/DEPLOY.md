# Putting SIP Calculator on the internet (AWS Lightsail, Mumbai)

About 30-40 minutes the first time. Cost: roughly US$5 a month for the server (check Lightsail's price page); the DuckDNS name is free.
Without accounts (the default) your SIP list stays in your own browser; the server keeps no data, and anyone with the link sees only a password page. From V76 you can switch on accounts, where each person's list is kept in a database on the server: see "Accounts and the database (V76)" at the end.

## 1. Create the server
1. Sign in at https://lightsail.aws.amazon.com and click **Create instance**.
2. Region: **Mumbai (ap-south-1)**. Platform: **Linux/Unix**. Blueprint: **OS only -> Ubuntu 24.04 LTS**.
3. Plan: the cheapest one with **at least 1 GB memory** (the setup adds a little swap, so 512 MB also works but is slower to install).
4. Name it `sip` and click **Create instance**.
5. Open the instance -> **Networking** tab:
   - **Create static IP** and attach it to this instance (free while attached; without it the address changes on every restart). Write the IP down.
   - Under **IPv4 Firewall** make sure **HTTP 80** and **HTTPS 443** are allowed (add HTTPS if missing). Keep SSH 22.

## 2. Get a free web name
1. Go to https://www.duckdns.org and sign in (Google/GitHub etc.).
2. Choose a name, e.g. `gdgsip`, and click **add domain**. Put your server's **static IP** in the "current ip" box and click **update ip**.
3. Your address will be `gdgsip.duckdns.org`. (Later, if you buy your own domain, point its A record at the same IP and re-run step 4 with the new name.)

## 3. Copy the app to the server
On your Windows computer, open PowerShell in the folder containing `sip-standalone.zip`.
In Lightsail go to **Account -> SSH keys** and download the default key for the Mumbai region (a `.pem` file). Then:

    scp -i "C:\path\to\LightsailDefaultKey-ap-south-1.pem" sip-standalone.zip ubuntu@YOUR_STATIC_IP:~

(Answer `yes` to the first-connection question. If Windows complains the key file permissions are too open, right-click the .pem -> Properties -> Security -> Advanced and leave only your own user with access.)

## 4. Run the setup
In the Lightsail page click **Connect using SSH** (browser terminal) and paste:

    sudo apt-get install -y unzip
    unzip -o sip-standalone.zip
    cd sip-standalone
    sudo bash deploy/setup.sh gdgsip.duckdns.org

Use your own web name. It asks you to choose the password for the page. When it finishes, open **https://gdgsip.duckdns.org**, sign in, and use the app as usual.
(The first visit may take a minute while the HTTPS certificate is issued. If it fails, check that step 2's IP is right and that ports 80 and 443 are open.)

## Later
- **New version:** upload the new zip (step 3), then `unzip -o` it, `cd sip-standalone`, `sudo bash deploy/update.sh`. Your password and address stay.
- **Change the password:** on the sign-in page, click **Change password** and type the current password, then the new one twice (at least 12 characters). Everyone else is signed out, and the wrong-password limit applies here too. It is kept on the server as a hash in `/var/lib/sip`.
- **Forgot the password:** connect to the server and run `sudo bash deploy/change-password.sh`. It also replaces a password that was changed on the page.
- **Is it running / what went wrong:** `systemctl status sip`, `journalctl -u sip -n 50`, `systemctl status caddy`.
- **Cost control:** in Lightsail set a billing alert in AWS Billing. Stopping the instance still bills; delete it to stop charges.

## What is different from the Windows copy
- A password page sits in front of everything (5 wrong tries per 10 minutes per address, then a wait). The session lasts 30 days; **Log out** is in the header.
- There is no Close app button (the server restarts itself if it ever stops).
- NAV data is remembered for 30 minutes so repeated clicks do not hammer the free NAV service, so **Refresh NAVs** can show the same data inside that window. NAVs only change once a day anyway.
- Use a strong password: the page is open to the whole internet.

## Moving to your own domain name (V74)

1. Buy the domain (for example at Cloudflare Registrar or Porkbun). Type any card details only on their site.
2. In the registrar's DNS page add an **A record**: name `@`, value = the server's public IP (the Elastic IP); optionally a second one for `www`. Leave the proxy off (DNS only) if the registrar offers one, so Caddy can get the certificate.
3. **Save your list first:** the list is kept in the browser, and a browser keeps it per web address, so the new address starts empty. On the old address press "Export list to Excel"; on the new one use the Excel upload. (This step goes away once the list is stored on the server.)
4. On the server: `cd ~/sip-standalone && sudo bash deploy/change-domain.sh your-new-domain.com`. It waits until the name points at the server, then switches Caddy: the new address serves the app, `www.` and the old address forward to it. If something fails, the old setup is put back.
5. Sign in again once on the new address.

### Keeping `www.` in the address bar (V75)
By default the bare name (`your-domain.com`) serves the app and `www.` forwards to it. To do it the other way round add `--www`:
`sudo bash deploy/change-domain.sh your-domain.com --www` (add the old name as a second word if the script cannot find it). Then `www.your-domain.com` serves the app and the bare name forwards to it. Your saved list in the browser and the login belong to the exact address, so upload your Excel list again after switching. It is safe to run again: the previous Caddyfile is kept as `Caddyfile.bak`.

## Accounts and the database (V76)

With accounts on, people sign in with an email and password and each account's SIP list is saved in MySQL on this server. It is **off until you run `deploy/setup-db.sh`**,
and you can turn it off again (see "Going back"). The email address is not checked and there is no reset email, so you reset forgotten passwords yourself (below).

### A. Try it on your own PC first (against your local MySQL)
1. In MySQL Workbench open your local connection and run (choose your own password, letters and digits only):

       CREATE DATABASE sip_test CHARACTER SET utf8mb4;
       CREATE USER 'sip_test'@'localhost' IDENTIFIED BY 'CHOOSE_A_PASSWORD';
       CREATE USER 'sip_test'@'127.0.0.1' IDENTIFIED BY 'CHOOSE_A_PASSWORD';
       GRANT ALL PRIVILEGES ON sip_test.* TO 'sip_test'@'localhost';
       GRANT ALL PRIVILEGES ON sip_test.* TO 'sip_test'@'127.0.0.1';

   Use a separate user like this, not `root`.
2. In the app folder copy `local-db.example.bat` to `local-db.bat` and put your password and your MySQL port in it (it is ignored by git). Run `run.bat` once if you have not, then double-click `run-local-accounts.bat`.
3. The page shows the sign-in screen. Create an account, add some SIPs, close the app, start it again: the list is still there. In Workbench the tables `users` and `sip_rows` appear in `sip_test`.

### B. Turn it on at the server
1. Upload and update as usual: `sudo bash deploy/update.sh` (this installs the new Python packages; the site still works the old way).
2. Install MySQL and switch accounts on: `sudo bash deploy/setup-db.sh` (a few minutes). It keeps MySQL small (about 150-250 MB) and writes the database password into `/etc/sip.env`, which only root can read.
3. Open the site, **Create a new account** (you are the first), and accept the offer to import the list your browser kept from before. Check that "Saved" shows in the header after a change, and that the same list appears on your phone after you sign in there.

### C. Looking after it
- **Accounts:** `sudo bash deploy/user-admin.sh list | status | reset-password EMAIL | delete EMAIL`. A forgotten password is replaced with `reset-password`; the person is signed out everywhere.
- **Sign-up on or off:** `sudo bash deploy/user-admin.sh signup closed` (or `open`). Existing accounts keep working when it is closed. At most `SIP_MAX_USERS` accounts (default 50) can exist.
- **Backups:** every night at 02:30 server time, kept 14 days in `/var/backups/sip`. Copy one to your PC now and then (the steps and the restore commands are at the top of `deploy/backup-db.sh`). A backup on the same machine is lost with the machine.
- **Look inside with Workbench (optional):** create a connection of type *Standard TCP/IP over SSH*: SSH host = your server, SSH user `ubuntu`, SSH key file = your `.pem`; MySQL host `127.0.0.1`, port 3306, user `sip`. The password is in `/etc/sip.env` (show it on the server with `sudo grep SIP_DB_URL /etc/sip.env` and never paste it anywhere). MySQL itself stays closed to the internet, so no port has to be opened.
- **Going back to the old shared password:** edit `/etc/sip.env`, delete the line `SIP_ACCOUNTS=1`, then `sudo systemctl restart sip`. The database is left alone; the old password and browser-kept lists work again.
- **Other people's data:** once others sign up, their holdings are on your server. Keep the server updated, keep `/etc/sip.env` and the `.pem` private, and tell people what is stored (email, a password hash and their SIP list). Each account can delete itself from the **Account** window.


### Updating to V77 (names, username, empty tables)
V77 adds `users.username`, `first_name` and `last_name`, and seven empty tables (nothing uses the tables yet). It is the usual update: `scp` the folder, then `sudo bash deploy/update.sh`. **Do not run `setup-db.sh` again.**
The database is upgraded by the app itself at its first start (adds only what is missing, drops nothing). As a habit, take a backup first: `sudo /usr/local/bin/sip-backup`.
Accounts made before V77 keep working with their email. After signing in, open **Account** and fill in "Your name and username": the header then says "Hi, <first name>" and the username can be used to sign in.
In MySQL Workbench, refresh the `sip` schema: the new tables appear next to `users` and `sip_rows`.


### Updating to V78 (admin, lock, new sign-in flow)
Usual update: `scp` the folder, then `sudo bash deploy/update.sh`. **Do not run `setup-db.sh` again.** Take a backup first if you like: `sudo /usr/local/bin/sip-backup`.
The app adds the column `users.is_locked` by itself at its first start (all accounts start unlocked).
"Login as admin" uses the shared password in `/etc/sip.env` (`SIP_PASSWORD`) or the one set with `deploy/change-password.sh`. Choose a long one: it can lock and delete every account.

## Updating to V79

Front end only (no database change). Standard update: back up, `scp -r` the folder (no `.pem` inside), `sudo bash deploy/update.sh`, Ctrl+F5, check the header says V79.

## Updating to V80

No database change. Standard update (back up, `scp -r` the folder with no `.pem` inside, `sudo bash deploy/update.sh`, Ctrl+F5, header says V80).

## Updating to V81

No database change. Standard update (back up, `scp -r` the folder with no `.pem` inside, `sudo bash deploy/update.sh`, Ctrl+F5, header says V81). V81 only adds fund-house addresses (`app/amc_sites.json`).

## Updating to V82

No database change. Standard update (back up, `scp -r` the folder with no `.pem` inside, `sudo bash deploy/update.sh`, Ctrl+F5, header says V82).

## Updating to V83

Same steps as every update (backup first: `sudo /usr/local/bin/sip-backup`; copy the folder with `scp`; on the server `sudo bash deploy/update.sh`; Ctrl+F5 and check the header says V83). No database change; do not run `setup-db.sh`. After the update, sign in, change a line: its number blinks green and **Update my saved list** lights up.

## Updating to V83.1

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No database change. Check: the tab reads "<your first name>'s portfolio" once you are signed in.

## Updating to V84

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No database change. The server downloads the fund list again on start; check Find fund name: the same fund no longer appears twice.

## Updating to V85

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No database change. Check: one gear button in the header (Account and Log out inside), a gear in each row's Actions column, and in the Admin window a Reset password button on every account.

## Updating to V86

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5 / reload on the phone). No database change. Check on a phone in portrait: each SIP card shows its number at the top left and the gear at the top right.

## Updating to V87

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No database change. Browsers keep tab icons for a long time: if the old icon still shows, close the tab and open it again (or clear the site's data) after the update.

## Updating to V88

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No database change. Check: on the login screen the version shows at the bottom left, also on Admin login.

## Updating to V89

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No database change. Check: the Results tables show Withdrawn, Switch in and Switch out; the Charts tab says Withdrawn.


## Updating to V90

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No database change (top-ups are stored inside the row's JSON). Check: an ongoing SIP's Actions menu has **Top-up**; adding one shows a line under the row and a "Top-up" transaction.

## Updating to V91

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). **Two new Python packages** (`pypdf`, `xlrd`, in `requirements.txt`): `update.sh` installs the requirements, so watch its output for them. No database change. Check: the main page has **Import transactions**; a CSV statement opens the review page.

## Updating to V91.1

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No new packages, no database change. Check: the header says V91.1 and an HDFC Mutual Fund account statement PDF is read on the Import transactions page.

## Updating to V91.2

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No new packages, no database change. Check: the header says V91.2 and the HDFC account statement PDF is read on the Import transactions page.

## Updating to V91.3

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No new packages, no database change. Check: the header says V91.3; "Update my saved list" shows its "Updated" message in the middle of the screen with the page dimmed.

## Updating to V91.4

Same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5). No new packages, no database change. Check: the header says V91.4 and an Axis Mutual Fund account statement PDF is read on the Import transactions page.

## Updating to V92

Nothing in the app changed (V92 only adds the `tests/` folder to the repo), so updating the server is optional. If you do: same steps as every update (backup first, `scp`, `sudo bash deploy/update.sh`, Ctrl+F5), no new packages, no database change; the header says V92. The `tests/` folder is not needed on the server: delete it from the folder before `scp` if you like.

## Updating to V93

Screen change only (one Switch column on the Combined line of the Results tab). Check there is no `.pem` file in the folder, then the same steps as every update: backup first (`sudo /usr/local/bin/sip-backup`), `scp`, `sudo bash deploy/update.sh`, Ctrl+F5. No new packages, no database change; do not run `setup-db.sh` again. The header says V93.

## Updating to V94

PDF statements of any fund house. **One new package** (`pypdfium2`): `update.sh` installs it by itself, so the server needs internet access during the update, as usual. No database change; do not run `setup-db.sh` again. Check there is no `.pem` file in the folder, then the same steps as every update: backup first (`sudo /usr/local/bin/sip-backup`), `scp`, `sudo bash deploy/update.sh`, Ctrl+F5. The header says V94. Check: import a PDF that failed before. On your own PC `run.bat` installs the new package at the first start; if a PDF still says that the package is missing, delete the `.venv` folder and start `run.bat` again.

## Updating to V95

Screen change only (the top section: small brightness button, bigger greeting, folded Account window, blank amount, matching file buttons). Check there is no `.pem` file in the folder, then the same steps as every update: backup first (`sudo /usr/local/bin/sip-backup`), `scp`, `sudo bash deploy/update.sh`, Ctrl+F5. No new packages, no database change; do not run `setup-db.sh` again. The header says V95.

## Updating to V96

Missing recent NAVs are filled in from AMFI. Check there is no `.pem` file in the folder, then the same steps as every update: backup first (`sudo /usr/local/bin/sip-backup`), `scp`, `sudo bash deploy/update.sh`, Ctrl+F5. No new packages, no database change, nothing to set; do not run `setup-db.sh` again. The header says V96. Check: press Calculate; while MFApi.in is behind, the "Last updated" line shows a newer NAV date and "newest days from AMFI". If the date stays old, wait a minute and calculate again, then look for "AMFI not used" in `sudo journalctl -u sip -n 50`. The server must be able to reach `www.amfiindia.com` (HTTPS, outgoing).

## Updating to V97

Market holiday lists: 2027 is now the official NSE list (the dates are the same as before), and a tentative 2028 list is added. Check there is no `.pem` file in the folder, then the same steps as every update: backup first (`sudo /usr/local/bin/sip-backup`), `scp`, `sudo bash deploy/update.sh`, Ctrl+F5. No new packages, no database change, nothing to set; do not run `setup-db.sh` again. The header says V97. Check: press Market Holidays; 2027 has no red "Tentative" line any more, and Year 2028 shows 18 holidays with the red line.

## Updating to V98

Account passwords can now be as short as 4 characters (before: 12). Check there is no `.pem` file in the folder, then the same steps as every update: backup first (`sudo /usr/local/bin/sip-backup`), `scp`, `sudo bash deploy/update.sh`, Ctrl+F5. No new packages, no database change, nothing to set; do not run `setup-db.sh` again. The header says V98. Check: open Account, then Change password; the label says "at least 4 characters". Existing passwords and the admin password stay as they are.
