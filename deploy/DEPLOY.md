# Putting SIP Calculator on the internet (AWS Lightsail, Mumbai)

About 30-40 minutes the first time. Cost: roughly US$5 a month for the server (check Lightsail's price page); the DuckDNS name is free.
Your SIP list stays in your own browser; the server keeps no data. Anyone with the link sees only a password page.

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
