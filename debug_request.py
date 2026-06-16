from fastapi.testclient import TestClient
import main

client = TestClient(main.app)
resp = client.get('/')
print('status', resp.status_code)
print('text', resp.text[:1000])
