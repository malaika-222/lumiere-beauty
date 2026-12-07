import os
import sys
import unittest
import json

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app
from database import init_db, get_db

class LumiereAPITestCase(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        init_db()

    def test_01_health_and_index(self):
        response = self.app.get('/')
        self.assertEqual(response.status_code, 200)

    def test_02_products_listing_and_filtering(self):
        # All products
        res = self.app.get('/api/products')
        data = json.loads(res.data)
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(len(data['products']), 15)

        # Category filter: skincare
        res_skin = self.app.get('/api/products?category=skincare')
        data_skin = json.loads(res_skin.data)
        self.assertTrue(all(p['category'] == 'skincare' for p in data_skin['products']))

        # Search filter
        res_search = self.app.get('/api/products?search=Toner')
        data_search = json.loads(res_search.data)
        self.assertTrue(any('Toner' in p['name'] for p in data_search['products']))

    def test_03_auth_flow(self):
        # Register new customer
        test_email = "testuser_unique@lumiere.com"
        # Cleanup in case already exists
        conn = get_db()
        conn.execute("DELETE FROM users WHERE email = ?", (test_email,))
        conn.commit()
        conn.close()

        reg_res = self.app.post('/api/auth/register', json={
            "name": "Camille Dupond",
            "email": test_email,
            "password": "Password123!",
            "phone": "+91 9988776655",
            "skin_type": "Dry & Dehydrated",
            "hair_goals": "Shine & Frizz Control"
        })
        self.assertEqual(reg_res.status_code, 201)
        reg_data = json.loads(reg_res.data)
        self.assertIn('token', reg_data)

        # Login
        login_res = self.app.post('/api/auth/login', json={
            "email": test_email,
            "password": "Password123!"
        })
        self.assertEqual(login_res.status_code, 200)
        login_data = json.loads(login_res.data)
        token = login_data['token']

        # Get Me Profile
        headers = {'Authorization': f'Bearer {token}'}
        me_res = self.app.get('/api/auth/me', headers=headers)
        self.assertEqual(me_res.status_code, 200)
        me_data = json.loads(me_res.data)
        self.assertEqual(me_data['user']['email'], test_email)

    def test_04_coupon_validation(self):
        res = self.app.post('/api/coupons/validate', json={
            "code": "VIVA20",
            "subtotal": 100.0,
            "is_member": True
        })
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data['valid'])
        self.assertEqual(data['coupon_discount'], 20.0)
        self.assertEqual(data['member_discount'], 10.0)

    def test_05_checkout_and_order_placement(self):
        # Login as existing customer
        login_res = self.app.post('/api/auth/login', json={
            "email": "customer@lumiere.com",
            "password": "Customer@123"
        })
        token = json.loads(login_res.data)['token']
        headers = {'Authorization': f'Bearer {token}'}

        # Get valid product ID
        prod_res = self.app.get('/api/products')
        first_pid = json.loads(prod_res.data)['products'][0]['id']

        # Place Order
        order_res = self.app.post('/api/orders/place', headers=headers, json={
            "customer_name": "Elena Rostova",
            "customer_email": "customer@lumiere.com",
            "customer_phone": "+91 9123456789",
            "shipping_address": "4B Royale Gardens",
            "city": "Bengaluru",
            "zip_code": "560001",
            "shipping_method": "Standard Delivery",
            "payment_method": "COD",
            "coupon_code": "WELCOME10",
            "items": [
                {"product_id": first_pid, "size": "50 mL", "quantity": 1}
            ]
        })
        self.assertEqual(order_res.status_code, 201)
        order_data = json.loads(order_res.data)
        self.assertIn("order_number", order_data)
        order_number = order_data["order_number"]

        # View Order Detail with Tracking
        detail_res = self.app.get(f'/api/orders/{order_number}')
        self.assertEqual(detail_res.status_code, 200)
        detail_data = json.loads(detail_res.data)
        self.assertEqual(detail_data['order']['order_number'], order_number)
        self.assertGreaterEqual(len(detail_data['order']['tracking_timeline']), 1)

    def test_06_admin_dashboard_access_and_metrics(self):
        # Try without auth (should fail 401)
        res_fail = self.app.get('/api/admin/metrics')
        self.assertEqual(res_fail.status_code, 401)

        # Login as customer and try (should fail 403)
        cust_res = self.app.post('/api/auth/login', json={
            "email": "customer@lumiere.com",
            "password": "Customer@123"
        })
        cust_token = json.loads(cust_res.data)['token']
        res_forbidden = self.app.get('/api/admin/metrics', headers={'Authorization': f'Bearer {cust_token}'})
        self.assertEqual(res_forbidden.status_code, 403)

        # Login as Admin (should succeed 200)
        admin_res = self.app.post('/api/auth/login', json={
            "email": "admin@lumiere.com",
            "password": "Admin@123"
        })
        admin_token = json.loads(admin_res.data)['token']
        admin_headers = {'Authorization': f'Bearer {admin_token}'}

        metrics_res = self.app.get('/api/admin/metrics', headers=admin_headers)
        self.assertEqual(metrics_res.status_code, 200)
        metrics_data = json.loads(metrics_res.data)
        self.assertIn('total_sales', metrics_data['metrics'])
        self.assertIn('total_orders', metrics_data['metrics'])

    def test_07_razorpay_endpoints(self):
        # Create test order
        create_res = self.app.post('/api/payments/razorpay/create-order', json={"amount": 85.00})
        self.assertEqual(create_res.status_code, 200)
        create_data = json.loads(create_res.data)
        self.assertIn('razorpay_order_id', create_data)

        # Verify payment signature
        verify_res = self.app.post('/api/payments/razorpay/verify', json={
            "razorpay_order_id": create_data['razorpay_order_id'],
            "razorpay_payment_id": "pay_test_998877",
            "razorpay_signature": "signature_test_abc"
        })
        self.assertEqual(verify_res.status_code, 200)
        verify_data = json.loads(verify_res.data)
        self.assertTrue(verify_data['verified'])

if __name__ == '__main__':
    unittest.main()
