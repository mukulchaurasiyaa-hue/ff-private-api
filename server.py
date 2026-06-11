from flask import Flask, request, jsonify
import requests
import random
import time
import os

app = Flask(__name__)

otp_store = {}
identity_store = {}

GARENA_BASE = "https://100067.connect.garena.com"
HEADERS = {
    "User-Agent": "GarenaMSDK/4.0.19P9(Redmi Note 5;Android 9;en;US;)",
    "Connection": "Keep-Alive",
    "Accept-Encoding": "gzip"
}

# ─── GENERATE OTP ───
def generate_otp():
    return str(random.randint(100000, 999999))

# ─── HOME ROUTE ───
@app.route('/')
def home():
    return jsonify({"status": "alive", "name": "FF Private API"})

# ─── SEND OTP TO CURRENT EMAIL ───
@app.route('/api/send_otp_current', methods=['GET'])
def send_otp_current():
    access_token = request.args.get('access_token')
    current_email = request.args.get('current_email')
    
    if not access_token or not current_email:
        return jsonify({"success": False, "error": "Missing access_token or current_email"})
    
    otp = generate_otp()
    otp_store[current_email] = {"otp": otp, "expires": time.time() + 300}
    
    print(f"\n[OTP SENT TO: {current_email}]")
    print(f"[YOUR OTP IS: {otp}]")
    print(f"[VALID FOR: 5 minutes]\n")
    
    return jsonify({
        "success": True,
        "data": {
            "message": "OTP sent successfully",
            "email": current_email
        }
    })

# ─── VERIFY OTP FOR CURRENT EMAIL ───
@app.route('/api/verify_otp_current', methods=['GET'])
def verify_otp_current():
    access_token = request.args.get('access_token')
    current_email = request.args.get('current_email')
    otp = request.args.get('otp')
    
    if not current_email or not otp:
        return jsonify({"success": False, "error": "Missing email or otp"})
    
    stored = otp_store.get(current_email)
    
    if not stored:
        return jsonify({"success": False, "error": "No OTP requested or OTP expired"})
    
    if time.time() > stored['expires']:
        del otp_store[current_email]
        return jsonify({"success": False, "error": "OTP expired"})
    
    if stored['otp'] != otp:
        return jsonify({"success": False, "error": "Invalid OTP"})
    
    identity_token = os.urandom(16).hex()
    identity_store[identity_token] = {
        "access_token": access_token,
        "email": current_email,
        "expires": time.time() + 3600
    }
    
    del otp_store[current_email]
    
    print(f"\n[IDENTITY TOKEN GENERATED: {identity_token}]")
    
    return jsonify({
        "success": True,
        "data": {
            "identity_token": identity_token,
            "message": "Identity verified"
        }
    })

# ─── SEND OTP TO NEW EMAIL ───
@app.route('/api/send_otp_new', methods=['GET'])
def send_otp_new():
    new_email = request.args.get('new_email')
    
    if not new_email:
        return jsonify({"success": False, "error": "Missing new email"})
    
    otp = generate_otp()
    otp_store[new_email] = {"otp": otp, "expires": time.time() + 300}
    
    print(f"\n[OTP SENT TO NEW EMAIL: {new_email}]")
    print(f"[YOUR OTP IS: {otp}]")
    print(f"[VALID FOR: 5 minutes]\n")
    
    return jsonify({
        "success": True,
        "data": {
            "message": "OTP sent to new email",
            "email": new_email
        }
    })

# ─── VERIFY OTP FOR NEW EMAIL ───
@app.route('/api/verify_otp_new', methods=['GET'])
def verify_otp_new():
    new_email = request.args.get('new_email')
    otp = request.args.get('otp')
    
    if not new_email or not otp:
        return jsonify({"success": False, "error": "Missing new_email or otp"})
    
    stored = otp_store.get(new_email)
    
    if not stored:
        return jsonify({"success": False, "error": "No OTP requested or OTP expired"})
    
    if time.time() > stored['expires']:
        del otp_store[new_email]
        return jsonify({"success": False, "error": "OTP expired"})
    
    if stored['otp'] != otp:
        return jsonify({"success": False, "error": "Invalid OTP"})
    
    verifier_token = os.urandom(16).hex()
    del otp_store[new_email]
    
    print(f"\n[VERIFIER TOKEN: {verifier_token}]")
    
    return jsonify({
        "success": True,
        "data": {
            "verifier_token": verifier_token,
            "message": "New email verified"
        }
    })

# ─── CHANGE BIND ───
@app.route('/api/change_bind', methods=['GET'])
def change_bind():
    access_token = request.args.get('access_token')
    new_email = request.args.get('new_email')
    identity_token = request.args.get('identity_token')
    verifier_token = request.args.get('verifier_token')
    
    if not all([access_token, new_email, identity_token, verifier_token]):
        return jsonify({"success": False, "error": "Missing required parameters"})
    
    # Check if identity token is valid
    stored_identity = identity_store.get(identity_token)
    if not stored_identity:
        return jsonify({"success": False, "error": "Invalid or expired identity token"})
    
    if time.time() > stored_identity['expires']:
        del identity_store[identity_token]
        return jsonify({"success": False, "error": "Identity token expired"})
    
    # Call the actual Garena API
    url = f"{GARENA_BASE}/api/v1/bind/change"
    params = {
        'access_token': access_token,
        'new_email': new_email,
        'identity_token': identity_token,
        'verifier_token': verifier_token
    }
    
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=30)
        print(f"\n[GARENA RESPONSE STATUS: {r.status_code}]")
        print(f"[GARENA RESPONSE: {r.text[:500]}]")
        
        try:
            data = r.json()
            if data.get('success'):
                del identity_store[identity_token]
                return jsonify(data)
            else:
                error_msg = "Garena API error"
                err_node = data.get('error', {})
                if isinstance(err_node, dict):
                    if err_node.get('garena_response', {}).get('error'):
                        error_msg = err_node['garena_response']['error']
                    elif err_node.get('error'):
                        error_msg = err_node['error']
                    elif err_node.get('message'):
                        error_msg = err_node['message']
                elif isinstance(err_node, str):
                    error_msg = err_node
                
                return jsonify({"success": False, "error": error_msg, "raw": data})
        except:
            return jsonify({"success": False, "error": f"Invalid Garena response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": f"Connection error: {str(e)}"})

# ─── CHECK BIND STATUS ───
@app.route('/api/check_bind', methods=['GET'])
def check_bind():
    access_token = request.args.get('access_token')
    
    if not access_token:
        return jsonify({"success": False, "error": "Missing access_token"})
    
    url = f"{GARENA_BASE}/api/v1/bind/status"
    
    try:
        r = requests.get(url, params={'access_token': access_token}, headers=HEADERS, timeout=15)
        print(f"\n[CHECK BIND STATUS: {r.status_code}]")
        
        try:
            data = r.json()
            return jsonify(data)
        except:
            return jsonify({"success": False, "error": f"Invalid response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ─── UNBIND WITH SECURITY CODE ───
@app.route('/api/unbind_with_security', methods=['GET'])
def unbind_with_security():
    access_token = request.args.get('access_token')
    security_code = request.args.get('security_code')
    
    if not access_token or not security_code:
        return jsonify({"success": False, "error": "Missing access_token or security_code"})
    
    url = f"{GARENA_BASE}/api/v1/bind/unbind"
    
    try:
        r = requests.get(url, params={
            'access_token': access_token,
            'security_code': security_code
        }, headers=HEADERS, timeout=15)
        
        print(f"\n[UNBIND WITH SEC: {r.status_code}]")
        
        try:
            data = r.json()
            return jsonify(data)
        except:
            return jsonify({"success": False, "error": f"Invalid response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ─── UNBIND FORGOT (Without Security Code) ───
@app.route('/api/unbind_forgot', methods=['GET'])
def unbind_forgot():
    access_token = request.args.get('access_token')
    identity_token = request.args.get('identity_token')
    
    if not access_token or not identity_token:
        return jsonify({"success": False, "error": "Missing access_token or identity_token"})
    
    stored = identity_store.get(identity_token)
    if not stored:
        return jsonify({"success": False, "error": "Invalid or expired identity token"})
    
    if time.time() > stored['expires']:
        del identity_store[identity_token]
        return jsonify({"success": False, "error": "Identity token expired"})
    
    url = f"{GARENA_BASE}/api/v1/bind/unbind/forgot"
    
    try:
        r = requests.get(url, params={
            'access_token': access_token,
            'identity_token': identity_token
        }, headers=HEADERS, timeout=15)
        
        print(f"\n[UNBIND FORGOT: {r.status_code}]")
        
        try:
            data = r.json()
            if data.get('success'):
                del identity_store[identity_token]
            return jsonify(data)
        except:
            return jsonify({"success": False, "error": f"Invalid response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ─── CANCEL BIND ───
@app.route('/api/cancel_bind', methods=['GET'])
def cancel_bind():
    access_token = request.args.get('access_token')
    
    if not access_token:
        return jsonify({"success": False, "error": "Missing access_token"})
    
    url = f"{GARENA_BASE}/api/v1/bind/cancel"
    
    try:
        r = requests.get(url, params={'access_token': access_token}, headers=HEADERS, timeout=15)
        
        try:
            return jsonify(r.json())
        except:
            return jsonify({"success": False, "error": f"Invalid response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ─── BIND NEW EMAIL ───
@app.route('/api/bind_new', methods=['GET'])
def bind_new():
    access_token = request.args.get('access_token')
    email = request.args.get('email')
    
    if not access_token or not email:
        return jsonify({"success": False, "error": "Missing access_token or email"})
    
    url = f"{GARENA_BASE}/api/v1/bind/new"
    
    try:
        r = requests.get(url, params={
            'access_token': access_token,
            'email': email
        }, headers=HEADERS, timeout=15)
        
        try:
            return jsonify(r.json())
        except:
            return jsonify({"success": False, "error": f"Invalid response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ─── CONFIRM BIND ───
@app.route('/api/confirm_bind', methods=['GET'])
def confirm_bind():
    access_token = request.args.get('access_token')
    email = request.args.get('email')
    otp = request.args.get('otp')
    security_code = request.args.get('security_code')
    
    if not all([access_token, email, otp, security_code]):
        return jsonify({"success": False, "error": "Missing required parameters"})
    
    url = f"{GARENA_BASE}/api/v1/bind/confirm"
    
    try:
        r = requests.get(url, params={
            'access_token': access_token,
            'email': email,
            'otp': otp,
            'security_code': security_code
        }, headers=HEADERS, timeout=15)
        
        try:
            return jsonify(r.json())
        except:
            return jsonify({"success": False, "error": f"Invalid response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ─── GET PLATFORMS ───
@app.route('/api/get_platforms', methods=['GET'])
def get_platforms():
    access_token = request.args.get('access_token')
    
    if not access_token:
        return jsonify({"success": False, "error": "Missing access_token"})
    
    url = f"{GARENA_BASE}/bind/app/platform/info/get"
    
    try:
        r = requests.get(url, params={'access_token': access_token}, headers=HEADERS, timeout=15)
        
        try:
            return jsonify(r.json())
        except:
            return jsonify({"success": False, "error": f"Invalid response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ─── REVOKE TOKEN ───
@app.route('/api/revoke_token', methods=['GET'])
def revoke_token():
    access_token = request.args.get('access_token')
    
    if not access_token:
        return jsonify({"success": False, "error": "Missing access_token"})
    
    url = f"{GARENA_BASE}/api/v1/token/revoke"
    
    try:
        r = requests.get(url, params={'access_token': access_token}, headers=HEADERS, timeout=15)
        
        try:
            return jsonify(r.json())
        except:
            return jsonify({"success": False, "error": f"Invalid response: {r.text[:200]}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
