from datetime import date, datetime
from pathlib import Path
from functools import wraps
from io import BytesIO
import os
import re
import secrets
import sqlite3
import hmac
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape

from flask import Flask, jsonify, redirect, render_template_string, request, url_for, flash, session, abort, send_file
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = bool(os.environ.get("RENDER"))
DB_PATH = Path(os.environ.get("SHOP_DB_PATH", Path(__file__).with_name("shop_stock.db")))

AUTH_PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{{ 'Create account' if mode=='register' else 'Sign in' }} | Little Ledger</title><style>
:root{--ink:#162b27;--muted:#6a7c76;--line:#e3e9e4;--paper:#f5f8f4;--green:#176b50}*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 20% 5%,#e2f1e7,transparent 45%),var(--paper);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;display:grid;place-items:center;padding:20px}.card{width:min(440px,100%);background:#fff;border:1px solid var(--line);border-radius:22px;padding:30px;box-shadow:0 18px 55px #203a2b12}.brand{display:flex;gap:12px;align-items:center;margin-bottom:23px}.logo{width:46px;height:46px;border-radius:15px;background:var(--green);color:white;display:grid;place-items:center;font-size:23px}.brand h1{font-size:21px;margin:0;line-height:1.2}.brand p{font-size:13px;color:var(--muted);margin:4px 0 0}.eyebrow{color:var(--green);font-size:11px;letter-spacing:.13em;font-weight:800;text-transform:uppercase}h2{font-size:26px;margin:5px 0}.intro{color:var(--muted);margin:0 0 20px}.field{margin:14px 0}.field label{display:block;font-size:13px;font-weight:700;margin-bottom:6px}.field input{width:100%;padding:12px;border:1px solid #d7e0d9;border-radius:11px;font:inherit}.field input:focus{outline:3px solid #3d967022;border-color:#3d9670}.btn{width:100%;border:0;background:var(--green);color:white;border-radius:11px;padding:12px;font:inherit;font-weight:750;cursor:pointer;margin-top:5px}.switch{text-align:center;margin:18px 0 0;color:var(--muted)}a{color:var(--green);font-weight:700}.notice{padding:10px 12px;border-radius:10px;background:#eaf5ec;color:#255f3e;font-size:13px;margin:12px 0}.notice.error{background:#fde5e2;color:#a23f36}.privacy{color:var(--muted);font-size:12px;margin:18px 0 0;padding-top:14px;border-top:1px solid var(--line)}
</style></head><body><main class="card"><div class="brand"><div class="logo">▦</div><div><h1>Little Ledger</h1><p>Small Shop Stock &amp; Expiry Tracker</p></div></div><div class="eyebrow">Your private workspace</div><h2>{{ 'Create your account' if mode=='register' else 'Welcome back' }}</h2><p class="intro">{{ 'Set up an account to keep your shop list separate.' if mode=='register' else 'Sign in to see your shop inventory.' }}</p>{% with messages=get_flashed_messages(with_categories=true) %}{% for category,message in messages %}<div class="notice {{ 'error' if category=='error' else '' }}">{{ message }}</div>{% endfor %}{% endwith %}<form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><div class="field"><label for="username">Username</label><input id="username" name="username" autocomplete="username" minlength="3" maxlength="32" pattern="[A-Za-z0-9_]+" required autofocus></div><div class="field"><label for="password">Password</label><input id="password" name="password" type="password" autocomplete="{{ 'new-password' if mode=='register' else 'current-password' }}" minlength="8" required></div>{% if mode=='register' %}<div class="field"><label for="confirm_password">Confirm password</label><input id="confirm_password" name="confirm_password" type="password" autocomplete="new-password" minlength="8" required></div>{% endif %}<button class="btn" type="submit">{{ 'Create account' if mode=='register' else 'Sign in' }}</button></form><p class="switch">{{ 'Already registered?' if mode=='register' else 'New to Little Ledger?' }} <a href="{{ url_for('login' if mode=='register' else 'register') }}">{{ 'Sign in' if mode=='register' else 'Create an account' }}</a></p><p class="privacy">Each account has its own stock list. Use a unique password, and don’t enter customer details. This demo’s free hosting may reset saved stock.</p></main></body></html>'''

LANDING_PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Little Ledger | Small Shop Stock and Expiry Tracker</title><meta name="description" content="Little Ledger helps small shops track product stock, expiry dates, sales, and barcode details in one simple dashboard."><link rel="canonical" href="https://small-shop-stock-tracker.onrender.com/"><style>
:root{--ink:#162b27;--muted:#60756c;--green:#176b50;--paper:#f5f8f4;--line:#e1e9e2}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% 0,#e2f1e7,transparent 45%),var(--paper);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}.wrap{max-width:960px;margin:auto;padding:26px 22px 56px}.top{display:flex;justify-content:space-between;align-items:center;gap:20px}.brand{display:flex;gap:12px;align-items:center;font-weight:800;font-size:20px}.logo{width:44px;height:44px;display:grid;place-items:center;border-radius:14px;background:var(--green);color:white;font-size:24px}.links{display:flex;gap:10px}.btn{display:inline-block;padding:10px 16px;border-radius:10px;background:var(--green);color:#fff;text-decoration:none;font-weight:750}.btn.alt{background:#e5f1e8;color:var(--green)}.hero{margin:72px 0 40px;max-width:720px}.eyebrow{color:var(--green);font-size:12px;letter-spacing:.13em;text-transform:uppercase;font-weight:800}.hero h1{font-size:clamp(34px,6vw,58px);line-height:1.08;letter-spacing:-.04em;margin:10px 0 16px}.hero p{font-size:18px;color:var(--muted);max-width:640px;margin:0 0 24px}.features{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.feature{background:white;border:1px solid var(--line);border-radius:16px;padding:20px}.feature h2{font-size:17px;margin:0 0 5px}.feature p{font-size:14px;color:var(--muted);margin:0}.note{margin:32px 0 0;padding:15px 17px;border-radius:12px;background:#fff8e9;color:#755311;font-size:13px}@media(max-width:650px){.wrap{padding:18px 15px 38px}.hero{margin:48px 0 28px}.features{grid-template-columns:1fr}.top{align-items:flex-start;flex-direction:column}}
</style></head><body><main class="wrap"><header class="top"><div class="brand"><span class="logo">▦</span><span>Little Ledger</span></div><nav class="links"><a class="btn alt" href="{{ url_for('login') }}">Sign in</a><a class="btn" href="{{ url_for('register') }}">Create account</a></nav></header><section class="hero"><div class="eyebrow">Small Shop Stock &amp; Expiry Tracker</div><h1>Keep your shop stock in good order.</h1><p>Little Ledger is a simple stock and expiry tracker for small shops. Record products, see low-stock and expiry alerts, track sales, and export your lists to Excel.</p><a class="btn" href="{{ url_for('register') }}">Get started</a></section><section class="features"><article class="feature"><h2>Know what is in stock</h2><p>Save product quantities, categories, supplier notes, and barcodes in your private shop list.</p></article><article class="feature"><h2>Catch low stock and expiry dates</h2><p>Set stock thresholds and expiry dates, then use browser alerts while the website is open.</p></article><article class="feature"><h2>Record sales and export</h2><p>Record a sale to reduce stock, review recent sales, and download Inventory and Sales sheets.</p></article></section><p class="note">Little Ledger is a student project and planning aid. Check product labels yourself. Free hosting may reset saved records; keep a backup.</p></main></body></html>'''

PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Little Ledger | Shop Stock & Expiry Tracker</title>
<style>
:root{--ink:#162b27;--muted:#6a7c76;--line:#e3e9e4;--paper:#f5f8f4;--white:#fff;--green:#176b50;--mint:#e1f4e9;--amber:#fff2d9;--red:#fde5e2;--shadow:0 12px 30px #203a2b10}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}button,input,select{font:inherit}.shell{max-width:1180px;margin:auto;padding:28px 22px 52px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:24px}.brand{display:flex;gap:12px;align-items:center}.logo{width:46px;height:46px;border-radius:15px;background:var(--green);color:white;display:grid;place-items:center;font-size:23px}.brand h1{font-size:21px;line-height:1.15;margin:0}.brand p{margin:3px 0 0;color:var(--muted);font-size:13px}.date{color:var(--muted);font-size:13px}.hero{background:linear-gradient(120deg,#173d32,#22694e);color:#fff;padding:26px 28px;border-radius:22px;box-shadow:var(--shadow);margin-bottom:20px}.hero h2{margin:0 0 5px;font-size:25px}.hero p{margin:0;color:#d3e9dd;max-width:650px}.stats{display:grid;grid-template-columns:repeat(5,1fr);gap:13px;margin:18px 0 22px}.stat{background:var(--white);padding:17px 19px;border:1px solid var(--line);border-radius:17px;box-shadow:var(--shadow)}.stat span{font-size:12px;color:var(--muted);display:block}.stat strong{font-size:26px;display:block;margin-top:3px}.stat .warn{color:#a86604}.stat .danger{color:#ba3f35}.layout{display:grid;grid-template-columns:330px 1fr;gap:18px;align-items:start}.card{background:var(--white);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow)}.form-card{padding:20px}.card h3{font-size:17px;margin:0 0 15px}.field{margin-bottom:12px}.field label{display:block;font-size:12px;font-weight:650;margin-bottom:5px;color:#41554e}.field input,.field select{width:100%;padding:10px 11px;border:1px solid #d7e0d9;border-radius:10px;background:#fff;color:var(--ink);outline:none}.field input:focus,.field select:focus{border-color:#3d9670;box-shadow:0 0 0 3px #3d967020}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}.btn{border:0;border-radius:10px;padding:10px 14px;font-weight:700;cursor:pointer}.btn-primary{background:var(--green);color:#fff;width:100%}.btn-primary:hover{background:#10563f}.btn-small{font-size:12px;padding:7px 10px;background:#edf4ef;color:#20543f}.btn-danger{background:#fff0ee;color:#a53d35}.inventory{padding:19px}.inv-head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:13px}.inv-head h3{margin:0}.search{width:230px;padding:9px 11px;border:1px solid var(--line);border-radius:10px}.filters{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:13px}.filter{border:1px solid var(--line);background:white;border-radius:999px;padding:6px 11px;font-size:12px;color:#52655d;cursor:pointer}.filter.active{background:#e7f3eb;color:#155c43;border-color:#cce5d3}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;min-width:650px}th{text-align:left;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.06em;padding:10px 9px;border-bottom:1px solid var(--line)}td{padding:12px 9px;border-bottom:1px solid #edf1ee;font-size:13px;vertical-align:middle}.product{font-weight:700}.sub{font-size:11px;color:var(--muted)}.badge{display:inline-flex;padding:4px 8px;border-radius:999px;font-size:11px;font-weight:700;white-space:nowrap}.ok{background:var(--mint);color:#246744}.soon{background:var(--amber);color:#8a5b0a}.expired{background:var(--red);color:#a23f36}.none{background:#eef1ef;color:#56665f}.qty{font-weight:750}.low{color:#bd5b32}.actions{display:flex;gap:5px;align-items:center}.qty-form{display:flex;align-items:center;gap:5px}.qty-form input{width:62px;padding:6px;border:1px solid var(--line);border-radius:7px}.empty{text-align:center;color:var(--muted);padding:34px 10px}.tool-btn{white-space:nowrap}.scan-box{width:min(560px,94vw);border:0;border-radius:18px;padding:20px;color:var(--ink)}.scan-box::backdrop{background:#10231dcc}.scan-box video{width:100%;max-height:55vh;object-fit:cover;background:#13251e;border-radius:12px}.scan-actions{display:flex;gap:8px;justify-content:flex-end;margin-top:12px}.sales-card{margin-top:18px;padding:19px}.sales-card h3{margin:0 0 10px}.notice{padding:10px 13px;margin:0 0 14px;border-radius:10px;background:#eaf5ec;color:#255f3e;font-size:13px}.notice.error{background:var(--red);color:#a23f36}.foot{margin:18px 2px;color:var(--muted);font-size:11px}.hidden{display:none!important}
@media(max-width:900px){.layout{grid-template-columns:1fr}.form-card{order:2}.stats{grid-template-columns:repeat(2,1fr)}}@media(max-width:560px){.shell{padding:17px 13px 35px}.hero{padding:22px 19px}.hero h2{font-size:22px}.date{display:none}.stats{gap:9px}.stat{padding:14px}.stat strong{font-size:22px}.inventory{padding:14px}.inv-head{align-items:flex-start;flex-direction:column}.search{width:100%}.grid2{gap:8px}}
</style>
</head><body><div class="shell">
<header class="top"><div class="brand"><div class="logo">▦</div><div><h1>Little Ledger</h1><p>Small Shop Stock & Expiry Tracker</p></div></div><div style="display:flex;align-items:center;gap:12px"><span class="date">{{ today_label }} · Signed in as <strong>{{ username }}</strong></span><form method="post" action="{{ url_for('logout') }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="btn btn-small" type="submit">Sign out</button></form></div></header>
<section class="hero"><h2>Your shop, in good order.</h2><p>Keep an eye on stock, spot products nearing expiry, and know what needs restocking—all in one simple dashboard.</p></section>
<section class="card" style="padding:15px 18px;margin:0 0 18px;display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap"><div><strong>Browser alerts</strong><div id="notification-status" class="sub">Turn on notifications to hear about low stock and expiry dates while this site is open.</div></div><button class="btn btn-small" id="enable-notifications" type="button">Enable browser notifications</button></section>
<section class="stats"><div class="stat"><span>Products in list</span><strong>{{ totals.products }}</strong></div><div class="stat"><span>Units on hand</span><strong>{{ totals.units }}</strong></div><div class="stat"><span>Sales today</span><strong>₹{{ '%.2f'|format(totals.sales_today) }}</strong></div><div class="stat"><span>Low stock</span><strong class="{{ 'warn' if totals.low else '' }}">{{ totals.low }}</strong></div><div class="stat"><span>Expired / expiring in 30 days</span><strong class="{{ 'danger' if totals.expiring else '' }}">{{ totals.expiring }}</strong></div></section>
{% with messages=get_flashed_messages(with_categories=true) %}{% for category,message in messages %}<div class="notice {{ 'error' if category=='error' else '' }}">{{ message }}</div>{% endfor %}{% endwith %}
<div class="layout"><section class="card form-card"><h3>Add a product</h3><form method="post" action="{{ url_for('add_product') }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}">
<div class="field"><label for="name">Product name *</label><input id="name" name="name" required maxlength="80" placeholder="e.g. Milk 500 ml"></div>
<div class="field"><label for="category">Category</label><input id="category" name="category" maxlength="40" placeholder="e.g. Dairy"></div>
<div class="grid2"><div class="field"><label for="quantity">Quantity *</label><input id="quantity" name="quantity" type="number" min="0" step="1" required value="1"></div><div class="field"><label for="unit">Unit</label><select id="unit" name="unit"><option>pieces</option><option>packs</option><option>bottles</option><option>kg</option><option>litres</option></select></div></div>
<div class="grid2"><div class="field"><label for="minimum">Low-stock alert at</label><input id="minimum" name="minimum" type="number" min="0" step="1" value="5"></div><div class="field"><label for="expiry">Expiry date</label><input id="expiry" name="expiry" type="date"></div></div>
<div class="field"><label for="barcode">Barcode (optional)</label><div style="display:flex;gap:7px"><input id="barcode" name="barcode" maxlength="80" placeholder="Scan or type code"><button class="btn btn-small tool-btn" id="open-scanner" type="button">Scan</button></div><div class="sub" id="scan-message">Camera scanning works in supported browsers; you can type a code too.</div></div><div class="grid2"><div class="field"><label for="cost">Cost per unit (₹)</label><input id="cost" name="cost" type="number" min="0" step="0.01" value="0"></div><div class="field"><label for="supplier">Supplier (optional)</label><input id="supplier" name="supplier" maxlength="60" placeholder="Supplier"></div></div>
<button class="btn btn-primary" type="submit">＋ Add to inventory</button></form></section>
<section class="card inventory"><div class="inv-head"><h3>Inventory</h3><div style="display:flex;gap:8px;flex-wrap:wrap"><a class="btn btn-small tool-btn" href="{{ url_for('export_xlsx') }}" style="text-decoration:none">Download Excel</a><input class="search" id="search" type="search" placeholder="Search products, category or barcode…" aria-label="Search products"></div></div>
<div class="filters"><button class="filter active" data-filter="all">All</button><button class="filter" data-filter="low">Low stock</button><button class="filter" data-filter="soon">Expiring soon</button><button class="filter" data-filter="expired">Expired</button></div>
<div class="table-wrap"><table><thead><tr><th>Product</th><th>Qty</th><th>Expiry</th><th>Unit cost</th><th>Record sale</th><th>Actions</th></tr></thead><tbody id="rows">
{% for item in items %}<tr data-search="{{ (item.name ~ ' ' ~ item.category ~ ' ' ~ item.barcode)|lower }}" data-low="{{ '1' if item.quantity <= item.minimum else '0' }}" data-expiry="{{ item.expiry_state }}"><td><div class="product">{{ item.name }}</div><div class="sub">{{ item.category or 'Uncategorised' }}{% if item.supplier %} · {{ item.supplier }}{% endif %}{% if item.barcode %} · Code {{ item.barcode }}{% endif %}</div></td><td><span class="qty {{ 'low' if item.quantity <= item.minimum else '' }}">{{ item.quantity }} {{ item.unit }}</span><div class="sub">Alert at {{ item.minimum }}</div></td><td>{% if item.expiry %}<span class="badge {{ item.expiry_state }}">{{ item.expiry_label }}</span>{% else %}<span class="badge none">No date</span>{% endif %}</td><td>₹{{ '%.2f'|format(item.cost) }}</td><td><form class="qty-form" method="post" action="{{ url_for('sell_product', item_id=item.id) }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input aria-label="Sale quantity for {{ item.name }}" name="quantity" type="number" min="1" max="{{ item.quantity if item.quantity > 0 else 1 }}" step="1" value="1"><button class="btn btn-small" type="submit" {% if item.quantity < 1 %}disabled{% endif %}>Sell</button></form></td><td><div class="actions"><form class="qty-form" method="post" action="{{ url_for('update_quantity', item_id=item.id) }}"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><input aria-label="New quantity for {{ item.name }}" name="quantity" type="number" min="0" step="1" value="{{ item.quantity }}"><button class="btn btn-small" type="submit">Save</button></form><form method="post" action="{{ url_for('delete_product', item_id=item.id) }}" onsubmit="return confirm('Remove this product from the list?')"><input type="hidden" name="csrf_token" value="{{ csrf_token }}"><button class="btn btn-small btn-danger" type="submit" aria-label="Delete {{ item.name }}">×</button></form></div></td></tr>{% else %}<tr id="empty"><td class="empty" colspan="6">No products yet. Add your first item using the form.</td></tr>{% endfor %}
</tbody></table></div><div class="foot">Stock value shown as a guide based on cost per unit × quantity. Expiry reminders use the date you enter; check product labels regularly.</div></section></div>
<section class="card sales-card"><h3>Recent sales</h3><div class="table-wrap"><table style="min-width:520px"><thead><tr><th>Product</th><th>Qty sold</th><th>Sale total</th><th>Time</th></tr></thead><tbody>{% for sale in recent_sales %}<tr><td>{{ sale.product_name }}</td><td>{{ sale.quantity }}</td><td>₹{{ '%.2f'|format(sale.quantity * sale.unit_price) }}</td><td>{{ sale.sold_at }}</td></tr>{% else %}<tr><td class="empty" colspan="4">No sales recorded yet.</td></tr>{% endfor %}</tbody></table></div></section>
<p class="foot">Each account has its own stock list. Demo notice: free hosting may reset records after a restart; keep a backed-up local copy. Avoid entering customer details. This student project is a planning aid, not a substitute for checking labels or accounting records.</p></div>
<script>
const search=document.getElementById('search');let active='all';function apply(){const q=search.value.trim().toLowerCase();document.querySelectorAll('#rows tr[data-search]').forEach(row=>{const textMatch=row.dataset.search.includes(q);let filterMatch=active==='all'||(active==='low'&&row.dataset.low==='1')||(active==='soon'&&row.dataset.expiry==='soon')||(active==='expired'&&row.dataset.expiry==='expired');row.classList.toggle('hidden',!(textMatch&&filterMatch));});}search.addEventListener('input',apply);document.querySelectorAll('.filter').forEach(btn=>btn.addEventListener('click',()=>{active=btn.dataset.filter;document.querySelectorAll('.filter').forEach(b=>b.classList.toggle('active',b===btn));apply();}));
const notifButton=document.getElementById('enable-notifications');const notifStatus=document.getElementById('notification-status');const alertStorageKey='little-ledger-active-alerts-v1-{{ user_id }}';let previousAlerts=new Set();try{previousAlerts=new Set(JSON.parse(localStorage.getItem(alertStorageKey)||'[]'));}catch{}
function updateNotificationUI(){if(!('Notification'in window)){notifStatus.textContent='This browser does not support desktop notifications.';notifButton.disabled=true;return;}if(Notification.permission==='granted'){notifStatus.textContent='Browser alerts are enabled. Keep this site open to receive alerts.';notifButton.textContent='Notifications enabled';notifButton.disabled=true;}else if(Notification.permission==='denied'){notifStatus.textContent='Notifications are blocked. Allow them for this site in your browser settings.';notifButton.textContent='Blocked in browser settings';notifButton.disabled=true;}else{notifStatus.textContent='Turn on notifications to hear about low stock and expiry dates while this site is open.';}}
async function checkAlerts(force=false){try{const response=await fetch('/api/alerts',{cache:'no-store'});if(!response.ok)return;const alerts=await response.json();const current=new Set(alerts.map(a=>a.key));if('Notification'in window&&Notification.permission==='granted'){for(const alert of alerts){if(force||!previousAlerts.has(alert.key)){new Notification(alert.title,{body:alert.message,tag:alert.key});}}}localStorage.setItem(alertStorageKey,JSON.stringify([...current]));previousAlerts=current;}catch{}}
notifButton.addEventListener('click',async()=>{if(!('Notification'in window))return;const permission=await Notification.requestPermission();updateNotificationUI();if(permission==='granted')await checkAlerts(true);});updateNotificationUI();checkAlerts();setInterval(()=>checkAlerts(),60000);
</script><dialog class="scan-box" id="scanner-dialog"><h3>Scan product barcode</h3><video id="scan-video" playsinline muted></video><p class="sub">Hold the barcode steady inside the camera view. Camera access is used only while this scanner is open.</p><div class="scan-actions"><button class="btn btn-small" id="close-scanner" type="button">Close scanner</button></div></dialog><script>
const scanDialog=document.getElementById('scanner-dialog'),scanVideo=document.getElementById('scan-video'),scanMessage=document.getElementById('scan-message');let cameraStream=null,scanFrame=0;
function stopScanner(){if(scanFrame)cancelAnimationFrame(scanFrame);scanFrame=0;if(cameraStream){cameraStream.getTracks().forEach(track=>track.stop());cameraStream=null;}scanVideo.srcObject=null;}
document.getElementById('close-scanner').addEventListener('click',()=>{stopScanner();scanDialog.close();});
document.getElementById('open-scanner').addEventListener('click',async()=>{scanDialog.showModal();if(!('BarcodeDetector'in window)||!navigator.mediaDevices?.getUserMedia){scanMessage.textContent='Camera scanning is not available here. Type the barcode into the field instead.';return;}try{const detector=new BarcodeDetector();cameraStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}}});scanVideo.srcObject=cameraStream;await scanVideo.play();scanMessage.textContent='Point the camera at a product barcode.';const read=async()=>{if(!cameraStream)return;try{const codes=await detector.detect(scanVideo);if(codes.length){document.getElementById('barcode').value=codes[0].rawValue;scanMessage.textContent='Barcode captured. Save the product to keep it.';stopScanner();scanDialog.close();return;}}catch{}scanFrame=requestAnimationFrame(read);};read();}catch{scanMessage.textContent='Camera permission was not granted. Type the barcode into the field instead.';stopScanner();}});scanDialog.addEventListener('cancel',stopScanner);
</script></body></html>'''


def connect_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with connect_db() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )''')
        db.execute('''CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '',
            quantity INTEGER NOT NULL DEFAULT 0,
            unit TEXT NOT NULL DEFAULT 'pieces',
            minimum INTEGER NOT NULL DEFAULT 0,
            expiry TEXT NOT NULL DEFAULT '',
            cost REAL NOT NULL DEFAULT 0,
            supplier TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
            barcode TEXT NOT NULL DEFAULT ''
        )''')
        columns = {row['name'] for row in db.execute('PRAGMA table_info(products)').fetchall()}
        if 'user_id' not in columns:
            db.execute('ALTER TABLE products ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE')
        if 'barcode' not in columns:
            db.execute("ALTER TABLE products ADD COLUMN barcode TEXT NOT NULL DEFAULT ''")
        db.execute('''CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL DEFAULT 0,
            sold_at TEXT NOT NULL
        )''')
        db.execute('CREATE INDEX IF NOT EXISTS idx_sales_user_date ON sales(user_id, sold_at)')
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_products_user_barcode ON products(user_id, barcode) WHERE barcode <> ''")
        db.execute('CREATE INDEX IF NOT EXISTS idx_products_user ON products(user_id)')


def csrf_value():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_urlsafe(32)
    return session['csrf_token']


@app.before_request
def protect_post_requests():
    if request.method == 'POST':
        sent = request.form.get('csrf_token', '')
        expected = session.get('csrf_token', '')
        if not expected or not sent or not hmac.compare_digest(sent, expected):
            abort(400, 'The page expired. Refresh it and try again.')


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('login', next=request.path))
        return view(*args, **kwargs)
    return wrapped


def auth_page(mode):
    return render_template_string(AUTH_PAGE, mode=mode, csrf_token=csrf_value())


@app.get('/login')
def login():
    if session.get('user_id'):
        return redirect(url_for('dashboard'))
    return auth_page('login')


@app.post('/login')
def login_submit():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    init_db()
    with connect_db() as db:
        user = db.execute('SELECT * FROM users WHERE username = ? COLLATE NOCASE', (username,)).fetchone()
    if not user or not check_password_hash(user['password_hash'], password):
        flash('Username or password is incorrect.', 'error')
        return auth_page('login'), 401
    session.clear()
    session['user_id'] = user['id']
    session['username'] = user['username']
    csrf_value()
    return redirect(url_for('dashboard'))


@app.get('/register')
def register():
    if session.get('user_id'):
        return redirect(url_for('dashboard'))
    return auth_page('register')


@app.post('/register')
def register_submit():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    if not re.fullmatch(r'[A-Za-z0-9_]{3,32}', username):
        flash('Use 3–32 letters, numbers, or underscores for your username.', 'error')
        return auth_page('register'), 400
    if len(password) < 8:
        flash('Choose a password with at least 8 characters.', 'error')
        return auth_page('register'), 400
    if password != request.form.get('confirm_password', ''):
        flash('The passwords do not match.', 'error')
        return auth_page('register'), 400
    init_db()
    try:
        with connect_db() as db:
            cursor = db.execute('INSERT INTO users (username,password_hash,created_at) VALUES (?,?,?)',
                                (username, generate_password_hash(password), datetime.now().isoformat(timespec='seconds')))
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        flash('That username is already in use. Please choose another.', 'error')
        return auth_page('register'), 409
    session.clear()
    session['user_id'] = user_id
    session['username'] = username
    csrf_value()
    return redirect(url_for('dashboard'))


@app.post('/logout')
@login_required
def logout():
    session.clear()
    return redirect(url_for('login'))


def parse_int(value, fallback=0):
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return fallback


@app.get('/')
def dashboard():
    if not session.get('user_id'):
        return render_template_string(LANDING_PAGE)
    init_db()
    today = date.today()
    with connect_db() as db:
        raw = db.execute('SELECT * FROM products WHERE user_id = ? ORDER BY name COLLATE NOCASE',
                         (session['user_id'],)).fetchall()
        sales_today = db.execute("SELECT COALESCE(SUM(quantity * unit_price),0) FROM sales WHERE user_id = ? AND date(sold_at) = date('now','localtime')", (session['user_id'],)).fetchone()[0]
        recent_sales = db.execute('SELECT product_name, quantity, unit_price, sold_at FROM sales WHERE user_id = ? ORDER BY id DESC LIMIT 12', (session['user_id'],)).fetchall()
    items = []
    for row in raw:
        item = dict(row)
        item['expiry_state'] = ''
        item['expiry_label'] = ''
        if item['expiry']:
            try:
                exp = date.fromisoformat(item['expiry'])
                days = (exp - today).days
                if days < 0:
                    item['expiry_state'] = 'expired'
                    item['expiry_label'] = f'Expired {abs(days)} day(s) ago'
                elif days <= 30:
                    item['expiry_state'] = 'soon'
                    item['expiry_label'] = 'Expires today' if days == 0 else f'In {days} day(s)'
                else:
                    item['expiry_state'] = 'ok'
                    item['expiry_label'] = exp.strftime('%d %b %Y')
            except ValueError:
                item['expiry_state'] = 'none'
                item['expiry_label'] = 'Check date'
        items.append(item)
    totals = {
        'products': len(items),
        'units': sum(p['quantity'] for p in items),
        'low': sum(1 for p in items if p['quantity'] <= p['minimum']),
        'expiring': sum(1 for p in items if p['expiry_state'] in ('soon', 'expired')),
        'sales_today': sales_today,
    }
    return render_template_string(PAGE, items=items, totals=totals,
                                  today_label=today.strftime('%A, %d %B %Y'),
                                  username=session.get('username', ''), user_id=session['user_id'],
                                  recent_sales=recent_sales,
                                  csrf_token=csrf_value())


@app.post('/add')
@login_required
def add_product():
    name = request.form.get('name', '').strip()
    if not name:
        flash('Enter a product name first.', 'error')
        return redirect(url_for('dashboard'))
    expiry = request.form.get('expiry', '').strip()
    if expiry:
        try:
            date.fromisoformat(expiry)
        except ValueError:
            flash('Please enter a valid expiry date.', 'error')
            return redirect(url_for('dashboard'))
    try:
        cost = max(0.0, float(request.form.get('cost', '0') or 0))
    except ValueError:
        cost = 0.0
    try:
        with connect_db() as db:
            db.execute('''INSERT INTO products
                (name, category, quantity, unit, minimum, expiry, cost, supplier, created_at, user_id, barcode)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', (
                name[:80], request.form.get('category', '').strip()[:40],
                parse_int(request.form.get('quantity')), request.form.get('unit', 'pieces')[:20],
                parse_int(request.form.get('minimum')), expiry, cost,
                request.form.get('supplier', '').strip()[:60], datetime.now().isoformat(timespec='seconds'),
                session['user_id'], request.form.get('barcode', '').strip()[:80]))
    except sqlite3.IntegrityError:
        flash('That barcode is already saved for one of your products.', 'error')
        return redirect(url_for('dashboard'))
    flash(f'{name} added to inventory.')
    return redirect(url_for('dashboard'))


@app.post('/update/<int:item_id>')
@login_required
def update_quantity(item_id):
    qty = parse_int(request.form.get('quantity'))
    with connect_db() as db:
        db.execute('UPDATE products SET quantity = ? WHERE id = ? AND user_id = ?',
                   (qty, item_id, session['user_id']))
    flash('Quantity updated.')
    return redirect(url_for('dashboard'))


@app.post('/sell/<int:item_id>')
@login_required
def sell_product(item_id):
    quantity = parse_int(request.form.get('quantity'), fallback=0)
    if quantity < 1:
        flash('Enter a sale quantity of at least 1.', 'error')
        return redirect(url_for('dashboard'))
    with connect_db() as db:
        db.execute('BEGIN IMMEDIATE')
        item = db.execute('SELECT * FROM products WHERE id = ? AND user_id = ?', (item_id, session['user_id'])).fetchone()
        if not item:
            abort(404)
        if quantity > item['quantity']:
            flash(f"Only {item['quantity']} {item['unit']} available for {item['name']}.", 'error')
            return redirect(url_for('dashboard'))
        sold_at = datetime.now().isoformat(timespec='seconds')
        db.execute('UPDATE products SET quantity = quantity - ? WHERE id = ? AND user_id = ?', (quantity, item_id, session['user_id']))
        db.execute('INSERT INTO sales (user_id, product_id, product_name, quantity, unit_price, sold_at) VALUES (?,?,?,?,?,?)',
                   (session['user_id'], item_id, item['name'], quantity, item['cost'], sold_at))
    flash(f'Recorded sale of {quantity} {item["unit"]} of {item["name"]}.')
    return redirect(url_for('dashboard'))


def xlsx_sheet(rows):
    def column_name(number):
        result = ''
        while number:
            number, rem = divmod(number - 1, 26)
            result = chr(65 + rem) + result
        return result
    output = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    for row_num, row in enumerate(rows, 1):
        output.append(f'<row r="{row_num}">')
        for col_num, value in enumerate(row, 1):
            cell = f'{column_name(col_num)}{row_num}'
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                output.append(f'<c r="{cell}"><v>{value}</v></c>')
            else:
                output.append(f'<c r="{cell}" t="inlineStr"><is><t xml:space="preserve">{escape(str(value or ""))}</t></is></c>')
        output.append('</row>')
    output.append('</sheetData></worksheet>')
    return ''.join(output)


@app.get('/export.xlsx')
@login_required
def export_xlsx():
    init_db()
    with connect_db() as db:
        products = db.execute('SELECT name, category, quantity, unit, minimum, expiry, cost, supplier, barcode FROM products WHERE user_id = ? ORDER BY name COLLATE NOCASE', (session['user_id'],)).fetchall()
        sales = db.execute('SELECT product_name, quantity, unit_price, sold_at FROM sales WHERE user_id = ? ORDER BY sold_at DESC', (session['user_id'],)).fetchall()
    inventory_rows = [['Product', 'Category', 'Quantity', 'Unit', 'Low stock alert', 'Expiry date', 'Unit cost (INR)', 'Supplier', 'Barcode']]
    inventory_rows += [[row['name'], row['category'], row['quantity'], row['unit'], row['minimum'], row['expiry'], row['cost'], row['supplier'], row['barcode']] for row in products]
    sales_rows = [['Product', 'Quantity sold', 'Unit price (INR)', 'Sale total (INR)', 'Sold at']]
    sales_rows += [[row['product_name'], row['quantity'], row['unit_price'], row['quantity'] * row['unit_price'], row['sold_at']] for row in sales]
    file_data = BytesIO()
    with ZipFile(file_data, 'w', ZIP_DEFLATED) as book:
        book.writestr('[Content_Types].xml', '''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>''')
        book.writestr('_rels/.rels', '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>''')
        book.writestr('xl/workbook.xml', '''<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Inventory" sheetId="1" r:id="rId1"/><sheet name="Sales" sheetId="2" r:id="rId2"/></sheets></workbook>''')
        book.writestr('xl/_rels/workbook.xml.rels', '''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/></Relationships>''')
        book.writestr('xl/worksheets/sheet1.xml', xlsx_sheet(inventory_rows))
        book.writestr('xl/worksheets/sheet2.xml', xlsx_sheet(sales_rows))
    file_data.seek(0)
    return send_file(file_data, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name='little-ledger-stock.xlsx')


@app.post('/delete/<int:item_id>')
@login_required
def delete_product(item_id):
    with connect_db() as db:
        db.execute('DELETE FROM products WHERE id = ? AND user_id = ?', (item_id, session['user_id']))
    flash('Product removed.')
    return redirect(url_for('dashboard'))


@app.get('/api/alerts')
@login_required
def api_alerts():
    init_db()
    today = date.today()
    with connect_db() as db:
        rows = db.execute('SELECT id, name, quantity, minimum, expiry FROM products WHERE user_id = ? ORDER BY id',
                          (session['user_id'],)).fetchall()
    alerts = []
    for row in rows:
        if row['quantity'] <= row['minimum']:
            alerts.append({'key': f"{row['id']}|low", 'title': 'Low stock: ' + row['name'],
                           'message': f"Only {row['quantity']} unit(s) left; restock threshold is {row['minimum']}."})
        if row['expiry']:
            try:
                exp = date.fromisoformat(row['expiry'])
                days = (exp - today).days
                if days < 0:
                    alerts.append({'key': f"{row['id']}|expired|{row['expiry']}", 'title': 'Expired: ' + row['name'],
                                   'message': 'This product expired on ' + exp.strftime('%d %b %Y') + '.'})
                elif days <= 30:
                    alerts.append({'key': f"{row['id']}|expiring|{row['expiry']}", 'title': 'Expiring soon: ' + row['name'],
                                   'message': 'Expiry date: ' + exp.strftime('%d %b %Y') + '.'})
            except ValueError:
                pass
    return jsonify(alerts)


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.get('/googleed74fe59b5744e71.html')
def google_site_verification():
    return 'google-site-verification: googleed74fe59b5744e71.html', 200, {'Content-Type': 'text/html; charset=utf-8'}


@app.get('/robots.txt')
def robots_txt():
    return 'User-agent: *\nAllow: /\nSitemap: https://small-shop-stock-tracker.onrender.com/sitemap.xml\n', 200, {'Content-Type': 'text/plain; charset=utf-8'}


@app.get('/sitemap.xml')
def sitemap_xml():
    updated = date.today().isoformat()
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://small-shop-stock-tracker.onrender.com/</loc><lastmod>{updated}</lastmod></url>
  <url><loc>https://small-shop-stock-tracker.onrender.com/login</loc><lastmod>{updated}</lastmod></url>
</urlset>''', 200, {'Content-Type': 'application/xml; charset=utf-8'}


if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)




