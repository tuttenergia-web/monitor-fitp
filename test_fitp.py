import requests

url = "https://dp-myfit-test-function-v2.azurewebsites.net/api/v2/tornei/puc/list"

payload = {
    "guid": "",
    "profilazione": "",
    "fetchrows": 1
}

try:
    r = requests.post(url, json=payload, timeout=20)

    print("STATUS:", r.status_code)
    print("HEADERS:")
    print(r.headers)

    print("\nBODY:")
    print(r.text)

except Exception as e:
    print("ERRORE:", e)