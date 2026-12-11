def authenticate(page, site, email="athlete@example.test"):
    api = page.context.request
    account = {"email": email, "password": "ProgramExample"}
    origin = {"Origin": site}
    assert api.post(site + "/api/v1/auth/register", data=account, headers=origin).status == 201
    login = api.post(site + "/api/v1/auth/login", data=account, headers=origin)
    assert login.status == 200
    return {**origin, "X-CSRF-Token": login.headers["x-csrf-token"]}
