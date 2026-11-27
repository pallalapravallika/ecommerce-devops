# Mobile & Laptop E-Commerce — Educational Starter

This is a learning starter for Flask + SQLAlchemy + Docker + AKS. It is **not production-ready**.

## Included
- Customer registration/login with password hashing
- Customer product browsing, cart, demo checkout and order history
- Five seeded stores
- Employee/admin protected product-add route (accounts must be provisioned separately)
- Dockerfile and starter Kubernetes manifests

## Local run
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app app init-db
flask --app app run --host=0.0.0.0 --port=8000
```

## Database
Defaults to SQLite for local learning. For Azure MySQL, set `DATABASE_URL` to:
`mysql+pymysql://USER:URL_ENCODED_PASSWORD@SERVER.mysql.database.azure.com:3306/ecommerce_db?ssl_ca=/etc/ssl/certs/ca-certificates.crt`

Do not commit credentials. Use Kubernetes Secret / managed identity in Azure. Confirm MySQL firewall/private networking permits AKS connectivity.

## Create first admin
Set `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` before running `flask --app app init-db`. Employee accounts must be provisioned securely; public registration only creates customers.

## Build in ACR
Run from this directory:
```bash
az acr build --registry acrpravallecommerce --image ecommerce-app:v1 .
```

## Important limitations before production
This starter needs additional work: migrations, CSRF protection, secure cookie settings, rate limiting, robust role/user management, inventory and transactional checkout, validated image upload to private Blob Storage, managed identity, TLS, backups, monitoring, tests and security review. Demo payment choices do not process real payments or collect card details.
