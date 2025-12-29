# TOWNZSQ
Townzsq MVP launch
Last Updated
This README was last updated on 9-9-2025.
A civic/political informative web application made up of certified voters (Permanent Voters Card a.k.a. PVC certified users, phase 2) 

Flow in the MVP stage
-users navigate to the site www.townzsq.com
-option to login manually, entering email and region or directly through google( if through google, a location request pop up is displayed)
the landing page is then displayed, consisting of information tabs and news article relating to the users selected region.

## Run locally and allow LAN access

To make the Flask development server accessible to other devices on the same local network (for testing on phones, other laptops, etc.), bind the server to all interfaces and ensure your firewall allows incoming connections to the chosen port (default 5000).

Example PowerShell run (from the project root):

```powershell
# activate your virtualenv first if you use one
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r flask_app\requirements.txt
# then run the app bound to all interfaces
setx FLASK_RUN_HOST 0.0.0.0 /M
setx FLASK_RUN_PORT 5000 /M
python -m flask_app.app
```

Notes:
- On Windows you may need to allow the port (default 5000) through Windows Firewall for private networks.
- After starting, find the host machine's LAN IP (e.g., 192.168.1.42) and open the app from another device at `http://192.168.1.42:5000`.
- For temporary runs without setting environment variables, the app defaults to `0.0.0.0:5000`.

Security reminder: The development server is not intended for production. Use this only for local testing on trusted networks.
