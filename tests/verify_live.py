import urllib.request
import json

def test():
    # 1. Index
    with urllib.request.urlopen('http://127.0.0.1:5000/') as r:
        assert r.status == 200, 'Index failed'
        print('1. Index page OK (200)')

    # 2. Admin
    with urllib.request.urlopen('http://127.0.0.1:5000/admin') as r:
        assert r.status == 200, 'Admin failed'
        print('2. Admin page OK (200)')

    # 3. Products
    with urllib.request.urlopen('http://127.0.0.1:5000/api/products') as r:
        data = json.loads(r.read().decode('utf-8'))
        products = data['products']
        assert len(products) >= 20, 'Not enough products'
        print(f'3. Products catalogue OK ({len(products)} products)')

    # 4. Batch products (recently viewed)
    p_ids = [products[0]['id'], products[1]['id']]
    req = urllib.request.Request(
        'http://127.0.0.1:5000/api/products/batch',
        data=json.dumps({'ids': p_ids}).encode('utf-8'),
        headers={'Content-Type': 'application/json'}
    )
    with urllib.request.urlopen(req) as r:
        batch_data = json.loads(r.read().decode('utf-8'))
        assert len(batch_data['products']) == 2, 'Batch failed'
        print(f"4. Recently viewed batch OK ({len(batch_data['products'])} items returned)")

    # 5. Forgot Password
    req_fp = urllib.request.Request(
        'http://127.0.0.1:5000/api/auth/forgot-password',
        data=json.dumps({'email': 'customer@lumiere.com'}).encode('utf-8'),
        headers={'Content-Type': 'application/json'}
    )
    with urllib.request.urlopen(req_fp) as r:
        fp_data = json.loads(r.read().decode('utf-8'))
        token = fp_data['reset_token']
        assert token, 'Reset token missing'
        print(f"5. Forgot password token generated OK: {token[:8]}...")

    # 6. Reset Password
    req_reset = urllib.request.Request(
        'http://127.0.0.1:5000/api/auth/reset-password',
        data=json.dumps({'reset_token': token, 'new_password': 'Customer@123'}).encode('utf-8'),
        headers={'Content-Type': 'application/json'}
    )
    with urllib.request.urlopen(req_reset) as r:
        reset_data = json.loads(r.read().decode('utf-8'))
        print(f"6. Password reset OK: {reset_data['message']}")

    # 7. Images check
    with urllib.request.urlopen('http://127.0.0.1:5000/images/calmroot-centella-toner.jpeg') as r:
        assert r.status == 200
        print('7. Normalized image serving OK (200)')

    with urllib.request.urlopen('http://127.0.0.1:5000/images/lumiere-placeholder.svg') as r:
        assert r.status == 200
        print('8. Unbreakable SVG fallback image OK (200)')

if __name__ == '__main__':
    test()
    print('\n*** ALL LIVE SERVER TESTS PASSED PERFECTLY! ***')
