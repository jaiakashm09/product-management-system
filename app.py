"""
Complete Inventory Management System
A full-featured Flask application with user authentication, product management,
stock tracking, and comprehensive stock management features.
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from functools import wraps
import os
import csv
import io
import random

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///inventory.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

# ============================================================================
# DATABASE MODELS
# ============================================================================

class User(UserMixin, db.Model):
    """User model for authentication"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='user')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    stock_movements = db.relationship('StockMovement', back_populates='user', lazy='dynamic')
    
    def set_password(self, password):
        """Set password hash"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Check password against hash"""
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else None
        }


class Product(db.Model):
    """Product model for inventory items"""
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50))
    quantity = db.Column(db.Integer, default=0)
    price = db.Column(db.Float, nullable=False, default=0.0)
    min_stock_level = db.Column(db.Integer, default=5)
    sku = db.Column(db.String(50), unique=True)
    location = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    stock_movements = db.relationship('StockMovement', back_populates='product', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'category': self.category or 'Uncategorized',
            'quantity': self.quantity,
            'price': float(self.price),
            'min_stock_level': self.min_stock_level,
            'sku': self.sku,
            'location': self.location,
            'status': self.get_status(),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M') if self.updated_at else None
        }
    
    def get_status(self):
        if self.quantity <= 0:
            return 'out_of_stock'
        elif self.quantity <= self.min_stock_level:
            return 'low_stock'
        else:
            return 'in_stock'
    
    def needs_reorder(self):
        return self.quantity <= self.min_stock_level


class StockMovement(db.Model):
    """Stock movement model for tracking inventory changes"""
    __tablename__ = 'stock_movements'
    
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    movement_type = db.Column(db.String(20), nullable=False)  # 'in', 'out', 'adjustment'
    quantity = db.Column(db.Integer, nullable=False)
    previous_quantity = db.Column(db.Integer)
    new_quantity = db.Column(db.Integer)
    notes = db.Column(db.Text)
    reference = db.Column(db.String(100))  # e.g., order number, invoice number
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    product = db.relationship('Product', back_populates='stock_movements')
    user = db.relationship('User', back_populates='stock_movements')
    
    def to_dict(self):
        return {
            'id': self.id,
            'product_id': self.product_id,
            'product_name': self.product.name if self.product else None,
            'product_sku': self.product.sku if self.product else None,
            'user': self.user.username if self.user else 'System',
            'movement_type': self.movement_type,
            'quantity': self.quantity,
            'previous_quantity': self.previous_quantity,
            'new_quantity': self.new_quantity,
            'notes': self.notes,
            'reference': self.reference,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else None
        }


# ============================================================================
# AUTHENTICATION
# ============================================================================

@login_manager.user_loader
def load_user(user_id):
    """Load user by ID"""
    return db.session.get(User, int(user_id))


def admin_required(f):
    """Admin required decorator"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function


# ============================================================================
# PAGE ROUTES (FIXED - All function names match url_for calls)
# ============================================================================

@app.route('/')
def index():
    """Home page"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember') == 'on'
        
        if not username or not password:
            flash('Please enter both username and password', 'danger')
            return render_template('login.html')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user, remember=remember)
            flash(f'Welcome back, {user.username}!', 'success')
            
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
            return render_template('login.html')
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    """Logout"""
    logout_user()
    session.clear()
    flash('You have been logged out successfully', 'success')
    return redirect(url_for('index'))


@app.route('/dashboard')
@login_required
def dashboard():
    """Dashboard page"""
    return render_template('dashboard.html', user=current_user)


@app.route('/stock')
@login_required
def stock():
    """Stock management page"""
    return render_template('stock.html', user=current_user)


@app.route('/products')
@login_required
def products():
    """Products management page"""
    return render_template('products.html', user=current_user)


@app.route('/reports')
@login_required
def reports():
    """Reports page"""
    return render_template('reports.html', user=current_user)


# ============================================================================
# API ROUTES - DASHBOARD
# ============================================================================

@app.route('/api/dashboard/stats')
@login_required
def api_dashboard_stats():
    """Get dashboard statistics"""
    try:
        # Product counts
        total_products = Product.query.count()
        low_stock = Product.query.filter(
            Product.quantity <= Product.min_stock_level,
            Product.quantity > 0
        ).count()
        out_of_stock = Product.query.filter(Product.quantity == 0).count()
        in_stock = total_products - low_stock - out_of_stock
        
        # Recent movements
        recent = StockMovement.query.order_by(
            StockMovement.created_at.desc()
        ).limit(10).all()
        
        # Low stock items
        low_stock_items = Product.query.filter(
            Product.quantity <= Product.min_stock_level
        ).all()
        
        # Calculate total value
        products = Product.query.all()
        total_value = sum(p.quantity * p.price for p in products)
        
        # Today's movements
        today = datetime.now().date()
        tomorrow = today + timedelta(days=1)
        today_movements = StockMovement.query.filter(
            StockMovement.created_at >= today,
            StockMovement.created_at < tomorrow
        ).count()
        
        return jsonify({
            'success': True,
            'data': {
                'total_products': total_products,
                'in_stock': in_stock,
                'low_stock': low_stock,
                'out_of_stock': out_of_stock,
                'total_value': total_value,
                'today_movements': today_movements,
                'recent_movements': [m.to_dict() for m in recent],
                'low_stock_items': [{
                    'id': p.id,
                    'name': p.name,
                    'quantity': p.quantity,
                    'min_stock': p.min_stock_level,
                    'category': p.category,
                    'status': p.get_status()
                } for p in low_stock_items]
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# API ROUTES - PRODUCTS
# ============================================================================

@app.route('/api/products', methods=['GET'])
@login_required
def api_get_products():
    """Get all products with optional filters"""
    try:
        query = Product.query
        
        # Apply filters
        category = request.args.get('category')
        status = request.args.get('status')
        search = request.args.get('search')
        
        if category:
            query = query.filter(Product.category == category)
        
        if search:
            query = query.filter(
                db.or_(
                    Product.name.ilike(f'%{search}%'),
                    Product.description.ilike(f'%{search}%'),
                    Product.sku.ilike(f'%{search}%')
                )
            )
        
        products = query.all()
        
        # Apply status filter (after query since it's computed)
        if status:
            if status == 'low_stock':
                products = [p for p in products if p.get_status() == 'low_stock']
            elif status == 'out_of_stock':
                products = [p for p in products if p.get_status() == 'out_of_stock']
            elif status == 'in_stock':
                products = [p for p in products if p.get_status() == 'in_stock']
        
        return jsonify({
            'success': True,
            'count': len(products),
            'data': [p.to_dict() for p in products]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/products/<int:product_id>', methods=['GET'])
@login_required
def api_get_product(product_id):
    """Get single product by ID"""
    try:
        product = Product.query.get_or_404(product_id)
        return jsonify({'success': True, 'data': product.to_dict()})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/products', methods=['POST'])
@login_required
def api_create_product():
    """Create new product"""
    try:
        data = request.json
        
        # Validate required fields
        if not data.get('name'):
            return jsonify({'success': False, 'error': 'Product name is required'}), 400
        
        # Generate SKU if not provided
        sku = data.get('sku')
        if not sku:
            sku = f"PRD-{random.randint(1000, 9999)}"
        
        # Check if SKU exists
        if Product.query.filter_by(sku=sku).first():
            return jsonify({'success': False, 'error': f'SKU {sku} already exists'}), 400
        
        product = Product(
            name=data['name'],
            description=data.get('description', ''),
            category=data.get('category', ''),
            quantity=int(data.get('quantity', 0)),
            price=float(data.get('price', 0)),
            min_stock_level=int(data.get('min_stock_level', 5)),
            sku=sku,
            location=data.get('location', '')
        )
        
        db.session.add(product)
        db.session.flush()
        
        # Record initial stock if quantity > 0
        if product.quantity > 0:
            movement = StockMovement(
                product_id=product.id,
                user_id=current_user.id,
                movement_type='in',
                quantity=product.quantity,
                previous_quantity=0,
                new_quantity=product.quantity,
                notes='Initial stock'
            )
            db.session.add(movement)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Product created successfully',
            'data': product.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/products/<int:product_id>', methods=['PUT'])
@login_required
def api_update_product(product_id):
    """Update product"""
    try:
        product = Product.query.get_or_404(product_id)
        data = request.json
        
        # Update fields
        product.name = data.get('name', product.name)
        product.description = data.get('description', product.description)
        product.category = data.get('category', product.category)
        product.price = float(data.get('price', product.price))
        product.min_stock_level = int(data.get('min_stock_level', product.min_stock_level))
        product.location = data.get('location', product.location)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Product updated successfully',
            'data': product.to_dict()
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/products/<int:product_id>', methods=['DELETE'])
@login_required
@admin_required
def api_delete_product(product_id):
    """Delete product"""
    try:
        product = Product.query.get_or_404(product_id)
        db.session.delete(product)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Product deleted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# API ROUTES - STOCK MANAGEMENT
# ============================================================================

@app.route('/api/stock/add', methods=['POST'])
@login_required
def api_add_stock():
    """Add stock to a product"""
    try:
        data = request.json
        product_id = data.get('product_id')
        quantity = int(data.get('quantity', 0))
        notes = data.get('notes', 'Stock added')
        reference = data.get('reference', '')
        
        if not product_id or quantity <= 0:
            return jsonify({
                'success': False, 
                'error': 'Valid product ID and positive quantity required'
            }), 400
        
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'success': False, 'error': 'Product not found'}), 404
        
        # Update product quantity
        old_quantity = product.quantity
        product.quantity += quantity
        
        # Record stock movement
        movement = StockMovement(
            product_id=product.id,
            user_id=current_user.id,
            movement_type='in',
            quantity=quantity,
            previous_quantity=old_quantity,
            new_quantity=product.quantity,
            notes=notes,
            reference=reference
        )
        
        db.session.add(movement)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Added {quantity} units to {product.name}',
            'data': {
                'product': product.to_dict(),
                'movement': movement.to_dict()
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/stock/remove', methods=['POST'])
@login_required
def api_remove_stock():
    """Remove stock from a product"""
    try:
        data = request.json
        product_id = data.get('product_id')
        quantity = int(data.get('quantity', 0))
        notes = data.get('notes', 'Stock removed')
        reference = data.get('reference', '')
        
        if not product_id or quantity <= 0:
            return jsonify({
                'success': False, 
                'error': 'Valid product ID and positive quantity required'
            }), 400
        
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'success': False, 'error': 'Product not found'}), 404
        
        if product.quantity < quantity:
            return jsonify({
                'success': False, 
                'error': f'Insufficient stock. Available: {product.quantity}'
            }), 400
        
        # Update product quantity
        old_quantity = product.quantity
        product.quantity -= quantity
        
        # Record stock movement
        movement = StockMovement(
            product_id=product.id,
            user_id=current_user.id,
            movement_type='out',
            quantity=quantity,
            previous_quantity=old_quantity,
            new_quantity=product.quantity,
            notes=notes,
            reference=reference
        )
        
        db.session.add(movement)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Removed {quantity} units from {product.name}',
            'data': {
                'product': product.to_dict(),
                'movement': movement.to_dict()
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/stock/adjust', methods=['POST'])
@login_required
def api_adjust_stock():
    """Adjust stock to exact quantity"""
    try:
        data = request.json
        product_id = data.get('product_id')
        new_quantity = int(data.get('quantity', 0))
        notes = data.get('notes', 'Stock adjustment')
        
        if not product_id or new_quantity < 0:
            return jsonify({
                'success': False, 
                'error': 'Valid product ID and non-negative quantity required'
            }), 400
        
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'success': False, 'error': 'Product not found'}), 404
        
        old_quantity = product.quantity
        if old_quantity == new_quantity:
            return jsonify({
                'success': True,
                'message': 'No adjustment needed',
                'data': product.to_dict()
            })
        
        # Determine movement type
        movement_type = 'in' if new_quantity > old_quantity else 'out'
        quantity_diff = abs(new_quantity - old_quantity)
        
        # Update product quantity
        product.quantity = new_quantity
        
        # Record stock movement
        movement = StockMovement(
            product_id=product.id,
            user_id=current_user.id,
            movement_type='adjustment',
            quantity=quantity_diff,
            previous_quantity=old_quantity,
            new_quantity=new_quantity,
            notes=f"Adjustment: {notes}"
        )
        
        db.session.add(movement)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Adjusted {product.name} stock from {old_quantity} to {new_quantity}',
            'data': {
                'product': product.to_dict(),
                'movement': movement.to_dict()
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/stock/movements', methods=['GET'])
@login_required
def api_get_stock_movements():
    """Get stock movements with filters"""
    try:
        query = StockMovement.query
        
        # Apply filters
        product_id = request.args.get('product_id')
        movement_type = request.args.get('type')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        limit = request.args.get('limit', type=int, default=100)
        
        if product_id:
            query = query.filter(StockMovement.product_id == product_id)
        
        if movement_type:
            query = query.filter(StockMovement.movement_type == movement_type)
        
        if start_date:
            start = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(StockMovement.created_at >= start)
        
        if end_date:
            end = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(StockMovement.created_at <= end)
        
        movements = query.order_by(StockMovement.created_at.desc()).limit(limit).all()
        
        return jsonify({
            'success': True,
            'count': len(movements),
            'data': [m.to_dict() for m in movements]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/stock/product/<int:product_id>/history', methods=['GET'])
@login_required
def api_product_stock_history(product_id):
    """Get stock movement history for a specific product"""
    try:
        product = Product.query.get_or_404(product_id)
        
        movements = StockMovement.query.filter_by(
            product_id=product_id
        ).order_by(
            StockMovement.created_at.desc()
        ).all()
        
        return jsonify({
            'success': True,
            'product': product.to_dict(),
            'movements': [m.to_dict() for m in movements]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/stock/bulk-import', methods=['POST'])
@login_required
@admin_required
def api_bulk_import_stock():
    """Bulk import stock from CSV"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        # Read CSV file
        stream = io.StringIO(file.stream.read().decode("UTF8"), newline=None)
        csv_data = csv.DictReader(stream)
        
        results = {
            'total': 0,
            'success': 0,
            'failed': 0,
            'errors': []
        }
        
        for row in csv_data:
            results['total'] += 1
            try:
                # Find product by SKU or name
                product = None
                if row.get('sku'):
                    product = Product.query.filter_by(sku=row['sku']).first()
                
                if not product and row.get('name'):
                    product = Product.query.filter_by(name=row['name']).first()
                
                if not product:
                    results['failed'] += 1
                    results['errors'].append(f"Row {results['total']}: Product not found - {row.get('name', 'Unknown')}")
                    continue
                
                quantity = int(row.get('quantity', 0))
                if quantity <= 0:
                    results['failed'] += 1
                    results['errors'].append(f"Row {results['total']}: Invalid quantity for {product.name}")
                    continue
                
                movement_type = row.get('type', 'in').lower()
                if movement_type not in ['in', 'out']:
                    movement_type = 'in'
                
                if movement_type == 'out' and product.quantity < quantity:
                    results['failed'] += 1
                    results['errors'].append(f"Row {results['total']}: Insufficient stock for {product.name}")
                    continue
                
                # Update stock
                old_quantity = product.quantity
                if movement_type == 'in':
                    product.quantity += quantity
                else:
                    product.quantity -= quantity
                
                # Record movement
                movement = StockMovement(
                    product_id=product.id,
                    user_id=current_user.id,
                    movement_type=movement_type,
                    quantity=quantity,
                    previous_quantity=old_quantity,
                    new_quantity=product.quantity,
                    notes=row.get('notes', 'Bulk import'),
                    reference=row.get('reference', '')
                )
                
                db.session.add(movement)
                results['success'] += 1
                
            except Exception as e:
                results['failed'] += 1
                results['errors'].append(f"Row {results['total']}: Error - {str(e)}")
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f"Import complete: {results['success']} succeeded, {results['failed']} failed",
            'data': results
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# API ROUTES - CATEGORIES
# ============================================================================

@app.route('/api/categories', methods=['GET'])
@login_required
def api_get_categories():
    """Get all unique categories"""
    try:
        categories = db.session.query(Product.category).distinct().all()
        categories = [c[0] for c in categories if c[0]]
        return jsonify({
            'success': True,
            'data': sorted(categories)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# API ROUTES - REPORTS
# ============================================================================

@app.route('/api/reports/summary')
@login_required
def api_report_summary():
    """Get inventory summary report"""
    try:
        products = Product.query.all()
        
        # Category breakdown
        categories = {}
        for p in products:
            cat = p.category or 'Uncategorized'
            if cat not in categories:
                categories[cat] = {
                    'name': cat,
                    'product_count': 0,
                    'total_quantity': 0,
                    'total_value': 0
                }
            
            categories[cat]['product_count'] += 1
            categories[cat]['total_quantity'] += p.quantity
            categories[cat]['total_value'] += p.quantity * p.price
        
        return jsonify({
            'success': True,
            'data': {
                'total_products': len(products),
                'total_categories': len(categories),
                'total_value': sum(p.quantity * p.price for p in products),
                'categories': list(categories.values())
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/reports/low-stock')
@login_required
def api_report_low_stock():
    """Get low stock report"""
    try:
        products = Product.query.filter(
            Product.quantity <= Product.min_stock_level
        ).all()
        
        return jsonify({
            'success': True,
            'count': len(products),
            'data': [{
                'id': p.id,
                'name': p.name,
                'sku': p.sku,
                'category': p.category,
                'quantity': p.quantity,
                'min_stock': p.min_stock_level,
                'status': p.get_status(),
                'location': p.location
            } for p in products]
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# DATABASE INITIALIZATION
# ============================================================================

@app.cli.command('init-db')
def init_db_command():
    """Initialize database with sample data"""
    print("Creating database tables...")
    db.create_all()
    
    # Create users
    print("Creating users...")
    
    # Delete existing users
    User.query.delete()
    
    admin = User(
        username='admin',
        email='admin@example.com',
        role='admin'
    )
    admin.set_password('admin123')
    db.session.add(admin)
    
    user = User(
        username='user',
        email='user@example.com',
        role='user'
    )
    user.set_password('user123')
    db.session.add(user)
    
    # Create sample products
    print("Creating sample products...")
    
    # Delete existing products
    Product.query.delete()
    
    products = [
        Product(
            name='Dell XPS 15 Laptop',
            description='15.6" 4K display, Intel i7, 16GB RAM, 512GB SSD',
            category='Electronics',
            quantity=15,
            price=1499.99,
            min_stock_level=5,
            sku='LAP-001',
            location='A1-B2'
        ),
        Product(
            name='HP LaserJet Printer',
            description='Wireless laser printer',
            category='Electronics',
            quantity=8,
            price=299.99,
            min_stock_level=3,
            sku='PRI-002',
            location='A2-B1'
        ),
        Product(
            name='Ergonomic Office Chair',
            description='Mesh back with lumbar support',
            category='Furniture',
            quantity=12,
            price=249.99,
            min_stock_level=4,
            sku='CHA-003',
            location='B1-C3'
        ),
        Product(
            name='A4 Copy Paper (Box)',
            description='5000 sheets, 80gsm',
            category='Stationery',
            quantity=50,
            price=45.99,
            min_stock_level=10,
            sku='PAP-004',
            location='C1-A1'
        ),
        Product(
            name='Wireless Mouse',
            description='Bluetooth mouse',
            category='Electronics',
            quantity=25,
            price=29.99,
            min_stock_level=8,
            sku='MOU-005',
            location='A3-B2'
        ),
        Product(
            name='Standing Desk',
            description='Electric height adjustable',
            category='Furniture',
            quantity=5,
            price=599.99,
            min_stock_level=2,
            sku='DES-006',
            location='B2-C4'
        )
    ]
    
    for p in products:
        db.session.add(p)
    
    db.session.flush()
    
    # Create sample stock movements
    print("Creating sample stock movements...")
    
    # Delete existing movements
    StockMovement.query.delete()
    
    movements = [
        StockMovement(
            product_id=products[0].id,
            user_id=admin.id,
            movement_type='in',
            quantity=10,
            previous_quantity=0,
            new_quantity=10,
            notes='Initial stock'
        ),
        StockMovement(
            product_id=products[0].id,
            user_id=admin.id,
            movement_type='out',
            quantity=2,
            previous_quantity=10,
            new_quantity=8,
            notes='Sold to customer'
        ),
        StockMovement(
            product_id=products[2].id,
            user_id=admin.id,
            movement_type='in',
            quantity=8,
            previous_quantity=0,
            new_quantity=8,
            notes='Initial stock'
        ),
        StockMovement(
            product_id=products[3].id,
            user_id=admin.id,
            movement_type='in',
            quantity=50,
            previous_quantity=0,
            new_quantity=50,
            notes='Initial stock'
        ),
        StockMovement(
            product_id=products[4].id,
            user_id=admin.id,
            movement_type='in',
            quantity=20,
            previous_quantity=0,
            new_quantity=20,
            notes='Initial stock'
        ),
        StockMovement(
            product_id=products[5].id,
            user_id=admin.id,
            movement_type='in',
            quantity=5,
            previous_quantity=0,
            new_quantity=5,
            notes='Initial stock'
        )
    ]
    
    for m in movements:
        db.session.add(m)
    
    db.session.commit()
    
    print("\n" + "="*60)
    print(" DATABASE INITIALIZED SUCCESSFULLY ".center(60, "="))
    print("="*60)
    print("\n🔑 Login Credentials:")
    print("   • Admin: admin / admin123")
    print("   • User:  user / user123")
    print("\n📦 Sample Products Created:")
    for p in products:
        print(f"   • {p.name} (Stock: {p.quantity})")
    print("\n📊 Stock Movements Created:", len(movements))
    print("="*60)


@app.cli.command('reset-db')
def reset_db_command():
    """Reset database"""
    import os
    import shutil
    
    db_path = 'instance/inventory.db'
    if os.path.exists(db_path):
        os.remove(db_path)
        print(f"✓ Removed database: {db_path}")
    
    # Remove any pycache
    pycache_path = 'instance/__pycache__'
    if os.path.exists(pycache_path):
        shutil.rmtree(pycache_path)
    
    db.create_all()
    print("✓ Database tables created")
    print("\n▶ Run 'flask init-db' to add sample data")


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found_error(error):
    if request.path.startswith('/api/'):
        return jsonify({'success': False, 'error': 'Endpoint not found'}), 404
    return "<h1>404 - Page Not Found</h1><p>The page you're looking for doesn't exist.</p><a href='/'>Go Home</a>", 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    if request.path.startswith('/api/'):
        return jsonify({'success': False, 'error': 'Internal server error'}), 500
    return "<h1>500 - Internal Server Error</h1><p>Something went wrong. Please try again.</p><a href='/'>Go Home</a>", 500


# ============================================================================
# CONTEXT PROCESSORS
# ============================================================================

@app.context_processor
def utility_processor():
    def now():
        return datetime.now()
    
    def format_currency(value):
        try:
            return f"${value:,.2f}"
        except:
            return "$0.00"
    
    return dict(
        now=now,
        format_currency=format_currency,
        app_name="InventoryPro"
    )


# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    # Ensure instance folder exists
    os.makedirs('instance', exist_ok=True)
    
    # Create database if not exists
    if not os.path.exists('instance/inventory.db'):
        with app.app_context():
            db.create_all()
            print("\n" + "="*60)
            print(" DATABASE CREATED ".center(60, "="))
            print("="*60)
            print("\n📁 New database created at: instance/inventory.db")
            print("\n▶ Run 'flask init-db' to add sample data.")
            print("▶ Or run 'flask reset-db' to reset the database.")
            print("="*60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)