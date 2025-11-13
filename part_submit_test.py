import json
import time
import random
import string
import requests

BASE = 'http://localhost:5000/api'

def rand_email():
    suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
    return f'test_{suffix}@slrtce.ac.in'

def main():
    email = rand_email()
    password = 'password123'
    name = 'Test User'

    # Signup
    r = requests.post(f'{BASE}/auth/signup', json={'email': email, 'password': password, 'name': name})
    print('Signup:', r.status_code, r.text[:200])

    # Login
    r = requests.post(f'{BASE}/auth/login', json={'email': email, 'password': password, 'role': 'faculty'})
    print('Login:', r.status_code, r.text[:200])
    data = r.json()
    token = data.get('token')
    headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}

    # Part B
    r = requests.post(f'{BASE}/forms/part-b', headers=headers, json={'totalScore': 10})
    print('Part B:', r.status_code, r.text[:200])

    # Part C
    r = requests.post(f'{BASE}/forms/part-c', headers=headers, json={'sample': 'c'})
    print('Part C:', r.status_code, r.text[:200])

    # Part D
    r = requests.post(f'{BASE}/forms/part-d', headers=headers, json={'sample': 'd'})
    print('Part D:', r.status_code, r.text[:200])

    # Part E
    r = requests.post(f'{BASE}/forms/part-e', headers=headers, json={'sample': 'e'})
    print('Part E:', r.status_code, r.text[:200])

    # Part F
    r = requests.post(f'{BASE}/forms/part-f', headers=headers, json={'sample': 'f'})
    print('Part F:', r.status_code, r.text[:200])

    # Submit to HOD
    r = requests.post(f'{BASE}/forms/submit-to-hod', headers=headers)
    print('Submit to HOD:', r.status_code, r.text[:200])

if __name__ == '__main__':
    main()