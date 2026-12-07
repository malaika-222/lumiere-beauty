import os
import sys
import unittest
import json

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app
from database import init_db, get_db

class LumiereFullStackE2ETest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()
        init_db()

    def test_01_complete_customer_and_admin_workflow(self):
        c = self.client

        # 1. Customer Registration
        import time
        cust_email = f"patron_{int(time.time())}@lumiere.com"
        # Cleanup if exists
        conn = get_db()
        conn.execute("DELETE FROM users WHERE email = 'sophie.monet@lumiere.com'")
        conn.commit()
        conn.close()

        res_reg = c.post('/api/auth/register', json={
            "name": "Sophie Monet",
            "email": "sophie.monet@lumiere.com",
            "password": "Password123!",
            "phone": "+91 9876501234",
            "skin_type": "Sensitive & Reactive",
            "hair_goals": "Damage Repair & Hydration"
        })
        self.assertEqual(res_reg.status_code, 201)
        reg_json = json.loads(res_reg.data)
        cust_token = reg_json["token"]
        cust_headers = {"Authorization": f"Bearer {cust_token}"}

        # 2. Add Saved Address
        res_addr = c.post('/api/addresses', headers=cust_headers, json={
            "full_name": "Sophie Monet",
            "phone": "+91 9876501234",
            "street": "Villa 12, Crescent Promenade, Indiranagar",
            "city": "Bengaluru",
            "state": "Karnataka",
            "zip_code": "560038",
            "is_default": 1
        })
        self.assertEqual(res_addr.status_code, 201)

        # 3. Browse Products & Filter
        res_prods = c.get('/api/products?category=skincare')
        self.assertEqual(res_prods.status_code, 200)
        prods_json = json.loads(res_prods.data)
        self.assertGreaterEqual(len(prods_json["products"]), 2)
        serum_id = prods_json["products"][0]["id"]
        second_id = prods_json["products"][1]["id"]

        # 4. Add to Wishlist & Verify
        res_wish = c.post('/api/wishlist/toggle', headers=cust_headers, json={"product_id": serum_id})
        self.assertEqual(res_wish.status_code, 200)

        res_wish_list = c.get('/api/wishlist', headers=cust_headers)
        self.assertIn(serum_id, json.loads(res_wish_list.data)["product_ids"])

        # 5. Add to Cart with 50 mL and 10 mL sizes
        res_cart1 = c.post('/api/cart', headers=cust_headers, json={
            "product_id": serum_id,
            "size": "50 mL",
            "quantity": 1
        })
        self.assertEqual(res_cart1.status_code, 200)

        res_cart2 = c.post('/api/cart', headers=cust_headers, json={
            "product_id": second_id,
            "size": "10 mL",
            "quantity": 2
        })
        self.assertEqual(res_cart2.status_code, 200)

        # Verify Cart Subtotal
        res_cart_get = c.get('/api/cart', headers=cust_headers)
        cart_data = json.loads(res_cart_get.data)
        self.assertEqual(len(cart_data["items"]), 2)
        self.assertGreater(cart_data["subtotal"], 0)

        # 6. Apply Promo Code VIVA20 ($20 off)
        res_promo = c.post('/api/coupons/validate', json={
            "code": "VIVA20",
            "subtotal": cart_data["subtotal"],
            "is_member": True
        })
        self.assertEqual(res_promo.status_code, 200)
        promo_data = json.loads(res_promo.data)
        self.assertTrue(promo_data["valid"])
        self.assertEqual(promo_data["coupon_discount"], 20.0)

        # 7. Razorpay Test Mode Order Creation and Verification
        res_rzp_order = c.post('/api/payments/razorpay/create-order', json={"amount": 75.00})
        self.assertEqual(res_rzp_order.status_code, 200)
        rzp_order_data = json.loads(res_rzp_order.data)
        rzp_order_id = rzp_order_data["razorpay_order_id"]

        res_rzp_verify = c.post('/api/payments/razorpay/verify', json={
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": "pay_test_sophie_9988",
            "razorpay_signature": "signature_test_valid"
        })
        self.assertEqual(res_rzp_verify.status_code, 200)
        self.assertTrue(json.loads(res_rzp_verify.data)["verified"])

        # 8. Place Complete Order
        res_place = c.post('/api/orders/place', headers=cust_headers, json={
            "customer_name": "Sophie Monet",
            "customer_email": "sophie.monet@lumiere.com",
            "customer_phone": "+91 9876501234",
            "shipping_address": "Villa 12, Crescent Promenade, Indiranagar",
            "city": "Bengaluru",
            "zip_code": "560038",
            "shipping_method": "VIP Express",
            "payment_method": "Razorpay",
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": "pay_test_sophie_9988",
            "coupon_code": "VIVA20",
            "items": [
                {"product_id": serum_id, "size": "50 mL", "quantity": 1}
            ]
        })
        self.assertEqual(res_place.status_code, 201)
        place_data = json.loads(res_place.data)
        order_num = place_data["order_number"]

        # 9. Verify Tracking Timeline has Initial Progression
        res_track = c.get(f'/api/orders/{order_num}')
        self.assertEqual(res_track.status_code, 200)
        order_detail = json.loads(res_track.data)["order"]
        self.assertEqual(order_detail["payment_status"], "Paid")
        self.assertGreaterEqual(len(order_detail["tracking_timeline"]), 2)

        # 10. Write Verified Product Review
        res_rev = c.post(f'/api/products/{serum_id}/reviews', headers=cust_headers, json={
            "rating": 5,
            "comment": "Exceptional hydration and sensorial feel. Highly recommended!"
        })
        self.assertEqual(res_rev.status_code, 201)

        # 11. Admin Login & Full Administrative Control
        res_admin_login = c.post('/api/auth/login', json={
            "email": "admin@lumiere.com",
            "password": "Admin@123"
        })
        self.assertEqual(res_admin_login.status_code, 200)
        admin_token = json.loads(res_admin_login.data)["token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # Check Admin Metrics
        res_metrics = c.get('/api/admin/metrics', headers=admin_headers)
        self.assertEqual(res_metrics.status_code, 200)
        metrics = json.loads(res_metrics.data)["metrics"]
        self.assertGreater(metrics["total_sales"], 0)
        self.assertGreater(metrics["total_orders"], 0)

        # Admin Updates Order Status to 'Shipped' -> pushes live tracking update!
        res_status_update = c.patch(f'/api/admin/orders/{order_num}/status', headers=admin_headers, json={
            "order_status": "Shipped",
            "tracking_note": "Hand-packaged in luxury protective casing and handed over to Air Express Hub.",
            "location": "Bengaluru Central Aviation Hub"
        })
        self.assertEqual(res_status_update.status_code, 200)

        # Customer views updated tracking
        res_cust_track = c.get(f'/api/orders/{order_num}')
        cust_track_data = json.loads(res_cust_track.data)["order"]
        self.assertEqual(cust_track_data["order_status"], "Shipped")
        stages = [t["stage"] for t in cust_track_data["tracking_timeline"]]
        self.assertIn("Shipped", stages)

        # Admin Updates Order to 'Delivered'
        c.patch(f'/api/admin/orders/{order_num}/status', headers=admin_headers, json={
            "order_status": "Delivered",
            "tracking_note": "Package received and signed for by customer.",
            "location": "Customer Residence"
        })

        # Customer Submits Return Request
        res_return_req = c.post(f'/api/orders/{order_num}/return', headers=cust_headers, json={
            "reason": "Fragrance sensitivity, requesting exchange for fragrance-free Centella formulation."
        })
        self.assertEqual(res_return_req.status_code, 200)

        # Admin Approves Return & Issues Refund
        res_admin_refund = c.patch(f'/api/admin/orders/{order_num}/refund-action', headers=admin_headers, json={
            "action": "approve",
            "note": "Return approved. Complimentary replacement formulation dispatched."
        })
        self.assertEqual(res_admin_refund.status_code, 200)

        # Verify final order status is 'Returned' / 'Refund Processed'
        res_final = c.get(f'/api/orders/{order_num}')
        final_order = json.loads(res_final.data)["order"]
        self.assertEqual(final_order["order_status"], "Returned")
        self.assertEqual(final_order["refund_status"], "Refund Processed")

        # 12. Newsletter and Contact Forms
        res_nl = c.post('/api/newsletter', json={"email": "sophie.society@lumiere.com"})
        self.assertEqual(res_nl.status_code, 200)

        res_contact = c.post('/api/contact', json={
            "name": "Sophie Monet",
            "email": "sophie.monet@lumiere.com",
            "subject": "Private Consultation Inquiry",
            "message": "Interested in booking a formulation consultation."
        })
        self.assertEqual(res_contact.status_code, 201)

if __name__ == '__main__':
    unittest.main()
