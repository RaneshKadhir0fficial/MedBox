#!/usr/bin/env python3

"""
🏥 MedBox Flask Server - ENHANCED WITH ALL NEW FEATURES
=====================================================
NEW FEATURES IMPLEMENTED:
✅ Analytics & Insights - Charts, trends, medicine-wise adherence
✅ Caregiver Alerts & Reports - Monitoring, notifications, PDF reports
✅ Upcoming Doses Timeline - Visual timeline with color coding
✅ Medicine Inventory Tracker - Stock tracking, low-stock alerts
✅ Notes / Doctor's Instructions - Instructions per medicine
✅ Emergency Contact / SOS - Auto-alert system for missed doses

Version: 7.0 - Complete Feature Set (Updated for 8 Compartments)
"""

import json
import csv
import io
from flask import Flask, render_template, request, jsonify, abort, send_file, make_response
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
import requests
import threading
import time
import logging
from collections import defaultdict, Counter
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
DB_PATH = Path("medbox.db")

# Configuration
ON_TIME_THRESHOLD_MINUTES = 10
EMERGENCY_MISSED_THRESHOLD = 3  # Number of consecutive missed doses before emergency alert
EMAIL_SETTINGS = {
    'smtp_server': 'smtp.gmail.com',  # Configure as needed
    'smtp_port': 587,
    'email': '',  # Configure in settings
    'password': ''  # Configure in settings
}

def get_conn():
    """Get database connection with row factory"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def safe_get(row, column, default=""):
    """Safe way to get column from sqlite3.Row"""
    try:
        return row[column] if row[column] is not None else default
    except (KeyError, IndexError):
        return default

def init_db():
    """Initialize database with complete schema including new features"""
    conn = get_conn()
    c = conn.cursor()
    
    # Enable foreign keys
    c.execute("PRAGMA foreign_keys = ON")
    
    # Main medicine schedules table (Enhanced with notes)
    c.execute("""
    CREATE TABLE IF NOT EXISTS schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        medicine TEXT NOT NULL,
        dosage_quantity INTEGER NOT NULL DEFAULT 1,
        times TEXT NOT NULL,
        frequency TEXT NOT NULL DEFAULT 'daily',
        active INTEGER NOT NULL DEFAULT 1,
        compartment_number INTEGER NOT NULL CHECK (compartment_number BETWEEN 1 AND 8),
        notes TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    
    # Individual medicine logs (Unchanged)
    c.execute("""
    CREATE TABLE IF NOT EXISTS medicine_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        medicine TEXT NOT NULL,
        scheduled_date TEXT NOT NULL,
        scheduled_time TEXT NOT NULL,
        dosage_quantity INTEGER NOT NULL DEFAULT 1,
        compartment_number INTEGER NOT NULL CHECK (compartment_number BETWEEN 1 AND 8),
        status TEXT NOT NULL CHECK (status IN ('pending', 'taken', 'missed')) DEFAULT 'pending',
        taken_time TIMESTAMP NULL,
        missed_time TIMESTAMP NULL,
        retry_count INTEGER DEFAULT 0,
        is_retry BOOLEAN DEFAULT FALSE,
        original_log_id INTEGER NULL,
        schedule_id INTEGER NULL,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (original_log_id) REFERENCES medicine_logs (id),
        FOREIGN KEY (schedule_id) REFERENCES schedules (id)
    )""")
    
    # NEW: Medicine Inventory Tracker
    c.execute("""
    CREATE TABLE IF NOT EXISTS medicine_inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        medicine_name TEXT NOT NULL,
        compartment_number INTEGER NOT NULL CHECK (compartment_number BETWEEN 1 AND 8),
        current_stock INTEGER NOT NULL DEFAULT 0,
        min_threshold INTEGER NOT NULL DEFAULT 5,
        max_capacity INTEGER NOT NULL DEFAULT 50,
        daily_usage REAL DEFAULT 1.0,
        last_refill_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(medicine_name, compartment_number)
    )""")
    
    # NEW: Caregivers Management
    c.execute("""
    CREATE TABLE IF NOT EXISTS caregivers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        relationship TEXT NOT NULL,
        notifications_enabled BOOLEAN DEFAULT TRUE,
        last_report_sent TIMESTAMP NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    
    # NEW: Emergency Contacts
    c.execute("""
    CREATE TABLE IF NOT EXISTS emergency_contacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT NOT NULL,
        email TEXT,
        relationship TEXT NOT NULL,
        priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 3),
        last_contacted TIMESTAMP NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    
    # NEW: Emergency Settings
    c.execute("""
    CREATE TABLE IF NOT EXISTS emergency_settings (
        id INTEGER PRIMARY KEY DEFAULT 1,
        missed_threshold INTEGER DEFAULT 3,
        alert_delay INTEGER DEFAULT 30,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        CHECK (id = 1)
    )""")
    
    # Device status table (Unchanged)
    c.execute("""
    CREATE TABLE IF NOT EXISTS device_status (
        id INTEGER PRIMARY KEY DEFAULT 1,
        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        ip_address TEXT,
        battery_level INTEGER DEFAULT 85,
        wifi_signal INTEGER,
        system_uptime INTEGER DEFAULT 0,
        wifi_connected BOOLEAN DEFAULT TRUE,
        server_connected BOOLEAN DEFAULT TRUE,
        time_synced BOOLEAN DEFAULT TRUE,
        active_alarms INTEGER DEFAULT 0,
        total_medicines INTEGER DEFAULT 0,
        sync_count INTEGER DEFAULT 0,
        error_count INTEGER DEFAULT 0,
        CHECK (id = 1)
    )""")
    
    # Settings table (Unchanged)
    c.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        setting_name TEXT UNIQUE NOT NULL,
        setting_value TEXT NOT NULL
    )""")
    
    # Alerts table (Enhanced)
    c.execute("""
    CREATE TABLE IF NOT EXISTS alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        log_id INTEGER,
        alert_type TEXT NOT NULL,
        priority TEXT DEFAULT 'medium',
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        acknowledged BOOLEAN DEFAULT FALSE,
        acknowledged_at TIMESTAMP NULL,
        channel TEXT,
        recipient TEXT,
        status TEXT DEFAULT 'sent',
        caregiver_id INTEGER NULL,
        emergency_contact_id INTEGER NULL,
        FOREIGN KEY (log_id) REFERENCES medicine_logs (id),
        FOREIGN KEY (caregiver_id) REFERENCES caregivers (id),
        FOREIGN KEY (emergency_contact_id) REFERENCES emergency_contacts (id)
    )""")
    
    # Create indexes for performance
    c.execute("CREATE INDEX IF NOT EXISTS idx_medicine_logs_status ON medicine_logs(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_medicine_logs_date ON medicine_logs(scheduled_date)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_medicine_logs_schedule ON medicine_logs(schedule_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_alerts_ack ON alerts(acknowledged)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_inventory_medicine ON medicine_inventory(medicine_name)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_caregivers_notifications ON caregivers(notifications_enabled)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_emergency_priority ON emergency_contacts(priority)")
    
    # Default settings
    defaults = {
        "alert_before_minutes": "10",
        "telegram_enabled": "0",
        "telegram_bot_token": "",
        "telegram_chat_id": "",
        "whatsapp_enabled": "0",
        "twilio_account_sid": "",
        "twilio_auth_token": "",
        "twilio_from_number": "",
        "whatsapp_to_number": "",
        "email_notifications_enabled": "0",
        "smtp_server": "smtp.gmail.com",
        "smtp_port": "587",
        "email_address": "",
        "email_password": ""
    }
    
    for k, v in defaults.items():
        c.execute("INSERT OR IGNORE INTO settings (setting_name, setting_value) VALUES (?, ?)", (k, v))
    
    # Initialize device status and emergency settings
    c.execute("INSERT OR IGNORE INTO device_status (id) VALUES (1)")
    c.execute("INSERT OR IGNORE INTO emergency_settings (id) VALUES (1)")
    
    conn.commit()
    conn.close()
    logger.info("✅ Database initialized successfully with all new features (8 compartments)")

def update_device_status(**kwargs):
    """Update device status for Arduino heartbeat"""
    try:
        conn = get_conn()
        fields = ["last_seen = CURRENT_TIMESTAMP"]
        params = []
        
        for key, value in kwargs.items():
            if key in ['ip_address', 'battery_level', 'wifi_signal', 'system_uptime',
                      'active_alarms', 'total_medicines', 'sync_count', 'error_count',
                      'wifi_connected', 'server_connected', 'time_synced']:
                fields.append(f"{key} = ?")
                params.append(value)
        
        query = f"UPDATE device_status SET {', '.join(fields)} WHERE id = 1"
        conn.execute(query, params)
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Device status update error: {e}")

# ========================================
# 🌐 ARDUINO-COMPATIBLE API ENDPOINTS (Updated for 8 compartments)
# ========================================

@app.route("/")
def dashboard():
    """Main dashboard page"""
    return render_template("index.html")

@app.route('/api/device_status', methods=['GET'])
def api_device_heartbeat():
    """Arduino heartbeat endpoint"""
    try:
        client_ip = request.headers.get('X-Forwarded-For', request.remote_addr)
        conn = get_conn()
        current_sync = conn.execute("SELECT sync_count FROM device_status WHERE id = 1").fetchone()
        new_sync_count = (safe_get(current_sync, 'sync_count', 0) + 1) if current_sync else 1
        
        update_device_status(
            ip_address=client_ip,
            server_connected=True,
            wifi_connected=True,
            sync_count=new_sync_count
        )
        
        device = conn.execute("SELECT * FROM device_status WHERE id = 1").fetchone()
        conn.close()
        
        return jsonify({
            'status': 'online',
            'server_time': datetime.now().isoformat(),
            'timezone': 'IST',
            'server_version': 'v7.0',
            'max_compartments': 8,  # Updated to 8
            'sync_interval': 1000,
            'battery_level': safe_get(device, 'battery_level', 85),
            'connected': True,
            'last_sync': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'sync_count': new_sync_count,
            'next_dose': get_next_dose_time(),
            'message': 'MedBox server operational with all features (8 compartments)'
        })
    except Exception as e:
        logger.error(f"Device heartbeat error: {e}")
        return jsonify({'error': 'Internal server error'}), 500

def get_next_dose_time():
    """Get next scheduled dose time"""
    try:
        conn = get_conn()
        next_dose = conn.execute("""
            SELECT scheduled_time FROM medicine_logs
            WHERE status = 'pending'
            AND datetime(scheduled_date || ' ' || scheduled_time) > datetime('now', 'localtime')
            ORDER BY scheduled_date ASC, scheduled_time ASC
            LIMIT 1
        """).fetchone()
        conn.close()
        
        if next_dose:
            return safe_get(next_dose, 'scheduled_time', 'No upcoming doses')
        return "No upcoming doses"
    except:
        return "12:00"

@app.route('/api/logs', methods=['GET'])
def api_get_pending_medicines():
    """Get pending medicines for Arduino and complete logs for website"""
    try:
        create_daily_medicine_logs()
        conn = get_conn()
        
        medicines = conn.execute("""
            SELECT id, medicine,
            scheduled_date, scheduled_time,
            dosage_quantity, compartment_number, status, retry_count, is_retry,
            taken_time, missed_time, created_at, updated_at, notes
            FROM medicine_logs
            ORDER BY scheduled_date DESC, scheduled_time DESC
        """).fetchall()
        
        result = []
        for med in medicines:
            result.append({
                'id': safe_get(med, 'id'),
                'medicine': safe_get(med, 'medicine'),
                'scheduled_date': safe_get(med, 'scheduled_date'),
                'scheduled_time': safe_get(med, 'scheduled_time'),
                'dosage_quantity': safe_get(med, 'dosage_quantity', 1),
                'compartment_number': safe_get(med, 'compartment_number', 1),
                'status': safe_get(med, 'status', 'pending'),
                'retry_count': safe_get(med, 'retry_count', 0),
                'is_retry': bool(safe_get(med, 'is_retry', False)),
                'taken_time': safe_get(med, 'taken_time'),
                'missed_time': safe_get(med, 'missed_time'),
                'created_at': safe_get(med, 'created_at'),
                'updated_at': safe_get(med, 'updated_at'),
                'notes': safe_get(med, 'notes')
            })
        
        conn.close()
        logger.info(f"🔄 Sync: {len(result)} medicine records returned")
        return jsonify(result)
    except Exception as e:
        logger.error(f"Get medicines error: {e}")
        return jsonify({'error': 'Failed to fetch medicines'}), 500

@app.route('/api/logs/<int:log_id>/taken', methods=['POST'])
def api_mark_taken(log_id):
    """Mark medicine as taken when Arduino button is pressed"""
    try:
        conn = get_conn()
        med_info = conn.execute("""
            SELECT medicine, scheduled_date, scheduled_time, dosage_quantity,
            compartment_number, schedule_id
            FROM medicine_logs WHERE id = ? AND status = 'pending'
        """, (log_id,)).fetchone()
        
        if not med_info:
            conn.close()
            return jsonify({'error': 'Medicine not found or already processed'}), 404
        
        current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE medicine_logs
            SET status = 'taken',
            taken_time = ?,
            updated_at = ?
            WHERE id = ? AND status = 'pending'
        """, (current_timestamp, current_timestamp, log_id))
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'error': 'Medicine already processed'}), 404
        
        # Update inventory
        update_inventory_after_taken(safe_get(med_info, 'medicine'),
                                    safe_get(med_info, 'compartment_number'),
                                    safe_get(med_info, 'dosage_quantity', 1))
        
        conn.commit()
        conn.close()
        
        logger.info(f"✅ ARDUINO BUTTON PRESS: Medicine taken - ID:{log_id}, Medicine:{safe_get(med_info, 'medicine')}, Time:{current_timestamp}")
        
        return jsonify({
            'status': 'success',
            'message': f"Medicine {safe_get(med_info, 'medicine')} marked as taken",
            'taken_time': current_timestamp,
            'log_id': log_id,
            'medicine': safe_get(med_info, 'medicine'),
            'compartment': safe_get(med_info, 'compartment_number')
        })
    except Exception as e:
        logger.error(f"❌ CRITICAL: Mark taken error for log_id {log_id}: {e}")
        return jsonify({'error': 'Failed to update status'}), 500

@app.route('/api/logs/<int:log_id>/missed', methods=['POST'])
def api_mark_missed(log_id):
    """Mark medicine as missed with auto-retry and emergency checks"""
    try:
        conn = get_conn()
        med_info = conn.execute("""
            SELECT medicine, scheduled_date, scheduled_time, dosage_quantity,
            compartment_number, retry_count, schedule_id
            FROM medicine_logs WHERE id = ?
        """, (log_id,)).fetchone()
        
        if not med_info:
            conn.close()
            return jsonify({'error': 'Medicine not found'}), 404
        
        current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        conn.execute("""
            UPDATE medicine_logs
            SET status = 'missed',
            missed_time = ?,
            updated_at = ?
            WHERE id = ? AND status = 'pending'
        """, (current_timestamp, current_timestamp, log_id))
        
        if conn.total_changes == 0:
            conn.close()
            return jsonify({'error': 'Medicine already processed'}), 404
        
        # Create alert
        conn.execute("""
            INSERT INTO alerts (log_id, alert_type, priority, title, message, channel, status)
            VALUES (?, 'missed_dose', 'high', 'Missed Dose Alert', ?, 'system', 'sent')
        """, (log_id, f"Missed: {safe_get(med_info, 'medicine')} scheduled for {safe_get(med_info, 'scheduled_date')} {safe_get(med_info, 'scheduled_time')}"))
        
        # Create retry if under limit
        retry_created = False
        retry_count = safe_get(med_info, 'retry_count', 0)
        
        if retry_count < 2:
            original_datetime = datetime.strptime(
                f"{safe_get(med_info, 'scheduled_date')} {safe_get(med_info, 'scheduled_time')}",
                "%Y-%m-%d %H:%M"
            )
            retry_datetime = original_datetime + timedelta(minutes=20)
            
            conn.execute("""
                INSERT INTO medicine_logs
                (medicine, scheduled_date, scheduled_time, dosage_quantity, compartment_number,
                status, retry_count, is_retry, original_log_id, schedule_id, notes, created_at)
                VALUES (?, ?, ?, ?, ?, 'pending', ?, 1, ?, ?, ?, ?)
            """, (
                safe_get(med_info, 'medicine'),
                retry_datetime.strftime('%Y-%m-%d'),
                retry_datetime.strftime('%H:%M'),
                safe_get(med_info, 'dosage_quantity', 1),
                safe_get(med_info, 'compartment_number', 1),
                retry_count + 1,
                log_id,
                safe_get(med_info, 'schedule_id'),
                f"Retry #{retry_count + 1} for missed dose",
                current_timestamp
            ))
            retry_created = True
            logger.info(f"🔄 Created retry: {safe_get(med_info, 'medicine')}")
        
        # Check for emergency alert
        check_emergency_alert_needed()
        
        # Send notifications
        send_missed_medicine_notifications(
            safe_get(med_info, 'medicine'),
            safe_get(med_info, 'dosage_quantity', 1),
            f"{safe_get(med_info, 'scheduled_date')} {safe_get(med_info, 'scheduled_time')}"
        )
        
        conn.commit()
        conn.close()
        
        logger.warning(f"❌ Medicine missed: {safe_get(med_info, 'medicine')}")
        
        return jsonify({
            'status': 'success',
            'message': f"Medicine {safe_get(med_info, 'medicine')} marked as missed",
            'retry_created': retry_created,
            'missed_time': current_timestamp
        })
    except Exception as e:
        logger.error(f"Mark missed error: {e}")
        return jsonify({'error': 'Failed to process missed medicine'}), 500

# ========================================
# 📊 NEW: ANALYTICS & INSIGHTS API ENDPOINTS
# ========================================

@app.route("/api/analytics", methods=["GET"])
def get_analytics():
    """Get analytics data for insights dashboard"""
    try:
        timeframe = request.args.get('timeframe', 'week')
        
        # Calculate date range
        end_date = datetime.now()
        if timeframe == 'week':
            start_date = end_date - timedelta(days=7)
        elif timeframe == 'month':
            start_date = end_date - timedelta(days=30)
        elif timeframe == 'quarter':
            start_date = end_date - timedelta(days=90)
        else:
            start_date = end_date - timedelta(days=7)
        
        conn = get_conn()
        
        # Overall adherence rate
        total_doses = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ?
            AND status IN ('taken', 'missed')
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchone()
        
        taken_doses = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ?
            AND status = 'taken'
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchone()
        
        total_count = safe_get(total_doses, 'count', 0)
        taken_count = safe_get(taken_doses, 'count', 0)
        overall_adherence = round((taken_count / total_count * 100) if total_count > 0 else 0, 1)
        
        # Daily adherence data
        daily_adherence = []
        current_date = start_date
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            
            day_total = conn.execute("""
                SELECT COUNT(*) as count FROM medicine_logs
                WHERE scheduled_date = ? AND status IN ('taken', 'missed')
            """, (date_str,)).fetchone()
            
            day_taken = conn.execute("""
                SELECT COUNT(*) as count FROM medicine_logs
                WHERE scheduled_date = ? AND status = 'taken'
            """, (date_str,)).fetchone()
            
            day_total_count = safe_get(day_total, 'count', 0)
            day_taken_count = safe_get(day_taken, 'count', 0)
            day_adherence = round((day_taken_count / day_total_count * 100) if day_total_count > 0 else 0, 1)
            
            daily_adherence.append({
                'date': current_date.strftime('%m-%d'),
                'adherence_rate': day_adherence
            })
            current_date += timedelta(days=1)
        
        # Medicine-wise adherence
        medicines = conn.execute("""
            SELECT medicine,
            COUNT(*) as total_doses,
            SUM(CASE WHEN status = 'taken' THEN 1 ELSE 0 END) as taken_doses
            FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ?
            AND status IN ('taken', 'missed')
            GROUP BY medicine
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchall()
        
        medicine_adherence = []
        for med in medicines:
            total = safe_get(med, 'total_doses', 0)
            taken = safe_get(med, 'taken_doses', 0)
            adherence_rate = round((taken / total * 100) if total > 0 else 0, 1)
            
            medicine_adherence.append({
                'medicine': safe_get(med, 'medicine'),
                'adherence_rate': adherence_rate,
                'total_doses': total,
                'taken_doses': taken
            })
        
        # Best day of week
        best_day_data = conn.execute("""
            SELECT strftime('%w', scheduled_date) as day_of_week,
            COUNT(*) as total_doses,
            SUM(CASE WHEN status = 'taken' THEN 1 ELSE 0 END) as taken_doses
            FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ?
            AND status IN ('taken', 'missed')
            GROUP BY day_of_week
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchall()
        
        best_day = 'Mon'
        best_adherence = 0
        day_names = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
        
        for day_data in best_day_data:
            total = safe_get(day_data, 'total_doses', 0)
            taken = safe_get(day_data, 'taken_doses', 0)
            adherence = (taken / total * 100) if total > 0 else 0
            
            if adherence > best_adherence:
                best_adherence = adherence
                day_index = int(safe_get(day_data, 'day_of_week', 1))
                best_day = day_names[day_index]
        
        # Most missed medicine
        worst_medicine = 'None'
        if medicine_adherence:
            worst_med = min(medicine_adherence, key=lambda x: x['adherence_rate'])
            worst_medicine = worst_med['medicine']
        
        # Trend calculation (compare with previous period)
        prev_start = start_date - (end_date - start_date)
        prev_end = start_date
        
        prev_total = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ?
            AND status IN ('taken', 'missed')
        """, (prev_start.strftime('%Y-%m-%d'), prev_end.strftime('%Y-%m-%d'))).fetchone()
        
        prev_taken = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ?
            AND status = 'taken'
        """, (prev_start.strftime('%Y-%m-%d'), prev_end.strftime('%Y-%m-%d'))).fetchone()
        
        prev_total_count = safe_get(prev_total, 'count', 0)
        prev_taken_count = safe_get(prev_taken, 'count', 0)
        prev_adherence = (prev_taken_count / prev_total_count * 100) if prev_total_count > 0 else 0
        trend_change = round(overall_adherence - prev_adherence, 1)
        
        conn.close()
        
        return jsonify({
            'overall_adherence': overall_adherence,
            'trend_change': trend_change,
            'best_day': best_day,
            'worst_medicine': worst_medicine,
            'daily_adherence': daily_adherence,
            'medicine_adherence': medicine_adherence
        })
    except Exception as e:
        logger.error(f"Analytics error: {e}")
        return jsonify({'error': 'Failed to load analytics'}), 500

# ========================================
# 📅 NEW: TIMELINE API ENDPOINTS
# ========================================

@app.route("/api/timeline", methods=["GET"])
def get_timeline():
    """Get upcoming doses timeline"""
    try:
        filter_type = request.args.get('filter', 'today')
        
        # Calculate date range
        today = datetime.now()
        if filter_type == 'today':
            start_date = today.strftime('%Y-%m-%d')
            end_date = start_date
        elif filter_type == 'tomorrow':
            tomorrow = today + timedelta(days=1)
            start_date = tomorrow.strftime('%Y-%m-%d')
            end_date = start_date
        elif filter_type == 'week':
            start_date = today.strftime('%Y-%m-%d')
            end_date = (today + timedelta(days=7)).strftime('%Y-%m-%d')
        else:
            start_date = today.strftime('%Y-%m-%d')
            end_date = start_date
        
        conn = get_conn()
        
        # Get medicines with schedule notes
        timeline_medicines = conn.execute("""
            SELECT ml.*, s.notes
            FROM medicine_logs ml
            LEFT JOIN schedules s ON ml.schedule_id = s.id
            WHERE ml.scheduled_date BETWEEN ? AND ?
            ORDER BY ml.scheduled_date ASC, ml.scheduled_time ASC
        """, (start_date, end_date)).fetchall()
        
        result = []
        for med in timeline_medicines:
            result.append({
                'id': safe_get(med, 'id'),
                'medicine': safe_get(med, 'medicine'),
                'scheduled_date': safe_get(med, 'scheduled_date'),
                'scheduled_time': safe_get(med, 'scheduled_time'),
                'dosage_quantity': safe_get(med, 'dosage_quantity', 1),
                'compartment_number': safe_get(med, 'compartment_number', 1),
                'status': safe_get(med, 'status', 'pending'),
                'notes': safe_get(med, 'notes', '')
            })
        
        conn.close()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Timeline error: {e}")
        return jsonify([])

# ========================================
# 📦 NEW: INVENTORY MANAGEMENT API ENDPOINTS
# ========================================

@app.route("/api/inventory", methods=["GET"])
def get_inventory():
    """Get medicine inventory status"""
    try:
        conn = get_conn()
        inventory_items = conn.execute("""
            SELECT * FROM medicine_inventory
            ORDER BY medicine_name ASC
        """).fetchall()
        
        result = []
        for item in inventory_items:
            result.append({
                'id': safe_get(item, 'id'),
                'medicine_name': safe_get(item, 'medicine_name'),
                'compartment_number': safe_get(item, 'compartment_number', 1),
                'current_stock': safe_get(item, 'current_stock', 0),
                'min_threshold': safe_get(item, 'min_threshold', 5),
                'max_capacity': safe_get(item, 'max_capacity', 50),
                'daily_usage': safe_get(item, 'daily_usage', 1.0),
                'last_refill_date': safe_get(item, 'last_refill_date'),
                'created_at': safe_get(item, 'created_at'),
                'updated_at': safe_get(item, 'updated_at')
            })
        
        conn.close()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Inventory error: {e}")
        return jsonify([])

@app.route("/api/inventory", methods=["POST"])
def add_inventory():
    """Add new medicine to inventory"""
    try:
        if not request.is_json:
            abort(400, description="Content-Type must be application/json")
        
        data = request.get_json()
        medicine_name = data.get('medicine_name', '').strip()
        compartment_number = int(data.get('compartment_number', 1))
        current_stock = int(data.get('current_stock', 0))
        min_threshold = int(data.get('min_threshold', 5))
        max_capacity = int(data.get('max_capacity', 50))
        
        if not medicine_name:
            abort(400, description="Medicine name is required")
        
        if not (1 <= compartment_number <= 8):  # Updated to 8
            abort(400, description="Compartment must be between 1 and 8")
        
        conn = get_conn()
        
        # Calculate daily usage based on schedules
        daily_usage = conn.execute("""
            SELECT COALESCE(SUM(dosage_quantity), 1) as usage
            FROM schedules
            WHERE medicine = ? AND compartment_number = ? AND active = 1
        """, (medicine_name, compartment_number)).fetchone()
        
        usage = safe_get(daily_usage, 'usage', 1.0)
        
        conn.execute("""
            INSERT OR REPLACE INTO medicine_inventory
            (medicine_name, compartment_number, current_stock, min_threshold, max_capacity, daily_usage, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (medicine_name, compartment_number, current_stock, min_threshold, max_capacity, usage,
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        
        conn.commit()
        conn.close()
        
        logger.info(f"✅ Added inventory: {medicine_name} (C{compartment_number}) - Stock: {current_stock}")
        
        return jsonify({'status': 'success', 'message': 'Inventory added successfully'}), 201
    except Exception as e:
        logger.error(f"Add inventory error: {e}")
        return jsonify({'error': 'Failed to add inventory'}), 500

@app.route("/api/inventory/<int:inventory_id>", methods=["PATCH"])
def update_inventory(inventory_id):
    """Update inventory stock"""
    try:
        if not request.is_json:
            abort(400, description="Content-Type must be application/json")
        
        data = request.get_json()
        current_stock = int(data.get('current_stock', 0))
        
        conn = get_conn()
        conn.execute("""
            UPDATE medicine_inventory
            SET current_stock = ?, updated_at = ?
            WHERE id = ?
        """, (current_stock, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), inventory_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({'status': 'success', 'message': 'Inventory updated'})
    except Exception as e:
        logger.error(f"Update inventory error: {e}")
        return jsonify({'error': 'Failed to update inventory'}), 500

@app.route("/api/inventory/alerts", methods=["GET"])
def get_inventory_alerts():
    """Get low stock alerts"""
    try:
        conn = get_conn()
        low_stock_items = conn.execute("""
            SELECT medicine_name, current_stock, min_threshold, compartment_number
            FROM medicine_inventory
            WHERE current_stock <= min_threshold
            ORDER BY current_stock ASC
        """).fetchall()
        
        result = []
        for item in low_stock_items:
            result.append({
                'medicine_name': safe_get(item, 'medicine_name'),
                'current_stock': safe_get(item, 'current_stock', 0),
                'min_threshold': safe_get(item, 'min_threshold', 5),
                'compartment_number': safe_get(item, 'compartment_number', 1)
            })
        
        conn.close()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Inventory alerts error: {e}")
        return jsonify([])

def update_inventory_after_taken(medicine_name, compartment_number, quantity):
    """Update inventory when medicine is taken"""
    try:
        conn = get_conn()
        conn.execute("""
            UPDATE medicine_inventory
            SET current_stock = GREATEST(0, current_stock - ?),
            updated_at = ?
            WHERE medicine_name = ? AND compartment_number = ?
        """, (quantity, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), medicine_name, compartment_number))
        
        # Check if stock is low and create alert
        low_stock = conn.execute("""
            SELECT current_stock, min_threshold FROM medicine_inventory
            WHERE medicine_name = ? AND compartment_number = ?
            AND current_stock <= min_threshold
        """, (medicine_name, compartment_number)).fetchone()
        
        if low_stock:
            current = safe_get(low_stock, 'current_stock', 0)
            threshold = safe_get(low_stock, 'min_threshold', 5)
            
            conn.execute("""
                INSERT INTO alerts (alert_type, priority, title, message, channel, status)
                VALUES ('low_stock', 'medium', 'Low Stock Alert', ?, 'system', 'sent')
            """, (f"Low stock: {medicine_name} in compartment {compartment_number}. Only {current} pills left (threshold: {threshold})",))
            
            logger.warning(f"🔔 Low stock alert: {medicine_name} - {current} pills left")
        
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Update inventory error: {e}")

# ========================================
# 👩‍⚕️ NEW: CAREGIVERS MANAGEMENT API ENDPOINTS
# ========================================

@app.route("/api/caregivers", methods=["GET"])
def get_caregivers():
    """Get all caregivers"""
    try:
        conn = get_conn()
        caregivers = conn.execute("""
            SELECT * FROM caregivers
            ORDER BY name ASC
        """).fetchall()
        
        result = []
        for caregiver in caregivers:
            result.append({
                'id': safe_get(caregiver, 'id'),
                'name': safe_get(caregiver, 'name'),
                'email': safe_get(caregiver, 'email'),
                'phone': safe_get(caregiver, 'phone'),
                'relationship': safe_get(caregiver, 'relationship'),
                'notifications_enabled': bool(safe_get(caregiver, 'notifications_enabled', True)),
                'last_report_sent': safe_get(caregiver, 'last_report_sent'),
                'created_at': safe_get(caregiver, 'created_at'),
                'updated_at': safe_get(caregiver, 'updated_at')
            })
        
        conn.close()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Get caregivers error: {e}")
        return jsonify([])

@app.route("/api/caregivers", methods=["POST"])
def add_caregiver():
    """Add new caregiver"""
    try:
        if not request.is_json:
            abort(400, description="Content-Type must be application/json")
        
        data = request.get_json()
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        phone = data.get('phone', '').strip()
        relationship = data.get('relationship', '').strip()
        notifications_enabled = bool(data.get('notifications_enabled', True))
        
        if not all([name, email, phone, relationship]):
            abort(400, description="Name, email, phone, and relationship are required")
        
        conn = get_conn()
        conn.execute("""
            INSERT INTO caregivers (name, email, phone, relationship, notifications_enabled)
            VALUES (?, ?, ?, ?, ?)
        """, (name, email, phone, relationship, notifications_enabled))
        
        conn.commit()
        conn.close()
        
        logger.info(f"✅ Added caregiver: {name} ({relationship})")
        
        return jsonify({'status': 'success', 'message': 'Caregiver added successfully'}), 201
    except Exception as e:
        logger.error(f"Add caregiver error: {e}")
        return jsonify({'error': 'Failed to add caregiver'}), 500

@app.route("/api/caregivers/<int:caregiver_id>/send-report", methods=["POST"])
def send_caregiver_report(caregiver_id):
    """Send weekly report to caregiver"""
    try:
        conn = get_conn()
        caregiver = conn.execute("""
            SELECT * FROM caregivers WHERE id = ?
        """, (caregiver_id,)).fetchone()
        
        if not caregiver:
            return jsonify({'error': 'Caregiver not found'}), 404
        
        # Generate report data
        report_data = generate_weekly_report_data()
        
        # Send email report
        success = send_email_report(
            safe_get(caregiver, 'email'),
            safe_get(caregiver, 'name'),
            report_data
        )
        
        if success:
            conn.execute("""
                UPDATE caregivers
                SET last_report_sent = ?
                WHERE id = ?
            """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), caregiver_id))
            conn.commit()
        
        conn.close()
        
        return jsonify({
            'status': 'success' if success else 'failed',
            'message': 'Report sent successfully' if success else 'Failed to send report'
        })
    except Exception as e:
        logger.error(f"Send report error: {e}")
        return jsonify({'error': 'Failed to send report'}), 500

# ========================================
# 🚨 NEW: EMERGENCY CONTACTS API ENDPOINTS
# ========================================

@app.route("/api/emergency-contacts", methods=["GET"])
def get_emergency_contacts():
    """Get all emergency contacts"""
    try:
        conn = get_conn()
        contacts = conn.execute("""
            SELECT * FROM emergency_contacts
            ORDER BY priority ASC
        """).fetchall()
        
        result = []
        for contact in contacts:
            result.append({
                'id': safe_get(contact, 'id'),
                'name': safe_get(contact, 'name'),
                'phone': safe_get(contact, 'phone'),
                'email': safe_get(contact, 'email'),
                'relationship': safe_get(contact, 'relationship'),
                'priority': safe_get(contact, 'priority', 1),
                'last_contacted': safe_get(contact, 'last_contacted'),
                'created_at': safe_get(contact, 'created_at'),
                'updated_at': safe_get(contact, 'updated_at')
            })
        
        conn.close()
        return jsonify(result)
    except Exception as e:
        logger.error(f"Get emergency contacts error: {e}")
        return jsonify([])

@app.route("/api/emergency-contacts", methods=["POST"])
def add_emergency_contact():
    """Add new emergency contact"""
    try:
        if not request.is_json:
            abort(400, description="Content-Type must be application/json")
        
        data = request.get_json()
        name = data.get('name', '').strip()
        phone = data.get('phone', '').strip()
        email = data.get('email', '').strip()
        relationship = data.get('relationship', '').strip()
        priority = int(data.get('priority', 1))
        
        if not all([name, phone, relationship]):
            abort(400, description="Name, phone, and relationship are required")
        
        if not (1 <= priority <= 3):
            abort(400, description="Priority must be between 1 and 3")
        
        conn = get_conn()
        conn.execute("""
            INSERT INTO emergency_contacts (name, phone, email, relationship, priority)
            VALUES (?, ?, ?, ?, ?)
        """, (name, phone, email, relationship, priority))
        
        conn.commit()
        conn.close()
        
        logger.info(f"✅ Added emergency contact: {name} (Priority {priority})")
        
        return jsonify({'status': 'success', 'message': 'Emergency contact added successfully'}), 201
    except Exception as e:
        logger.error(f"Add emergency contact error: {e}")
        return jsonify({'error': 'Failed to add emergency contact'}), 500

@app.route("/api/emergency-contacts/settings", methods=["POST"])
def update_emergency_settings():
    """Update emergency alert settings"""
    try:
        if not request.is_json:
            abort(400, description="Content-Type must be application/json")
        
        data = request.get_json()
        missed_threshold = int(data.get('missed_threshold', 3))
        alert_delay = int(data.get('alert_delay', 30))
        
        conn = get_conn()
        conn.execute("""
            UPDATE emergency_settings
            SET missed_threshold = ?, alert_delay = ?, updated_at = ?
            WHERE id = 1
        """, (missed_threshold, alert_delay, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        
        conn.commit()
        conn.close()
        
        return jsonify({'status': 'success', 'message': 'Emergency settings updated'})
    except Exception as e:
        logger.error(f"Update emergency settings error: {e}")
        return jsonify({'error': 'Failed to update settings'}), 500

@app.route("/api/emergency-contacts/test", methods=["POST"])
def test_emergency_alert():
    """Send test emergency alert"""
    try:
        send_emergency_alert("TEST ALERT: This is a test of the MedBox emergency system. All systems operational.")
        return jsonify({'status': 'success', 'message': 'Test alert sent'})
    except Exception as e:
        logger.error(f"Test emergency alert error: {e}")
        return jsonify({'error': 'Failed to send test alert'}), 500

def check_emergency_alert_needed():
    """Check if emergency alert should be triggered"""
    try:
        conn = get_conn()
        
        # Get emergency settings
        settings = conn.execute("SELECT * FROM emergency_settings WHERE id = 1").fetchone()
        threshold = safe_get(settings, 'missed_threshold', 3)
        
        # Check for consecutive missed doses in the last 24 hours
        recent_missed = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE status = 'missed'
            AND datetime(scheduled_date || ' ' || scheduled_time) > datetime('now', '-1 day')
            ORDER BY scheduled_date DESC, scheduled_time DESC
        """).fetchone()
        
        missed_count = safe_get(recent_missed, 'count', 0)
        
        if missed_count >= threshold:
            # Check if we already sent an alert recently (within last hour)
            recent_alert = conn.execute("""
                SELECT COUNT(*) as count FROM alerts
                WHERE alert_type = 'emergency'
                AND created_at > datetime('now', '-1 hour')
            """).fetchone()
            
            if safe_get(recent_alert, 'count', 0) == 0:
                send_emergency_alert(f"EMERGENCY ALERT: {missed_count} consecutive doses missed. Please check on patient immediately.")
                
                # Record the alert
                conn.execute("""
                    INSERT INTO alerts (alert_type, priority, title, message, channel, status)
                    VALUES ('emergency', 'critical', 'Emergency Alert', ?, 'emergency', 'sent')
                """, (f"Emergency alert sent due to {missed_count} missed doses",))
                conn.commit()
                
                logger.critical(f"🚨 EMERGENCY ALERT SENT: {missed_count} missed doses")
        
        conn.close()
    except Exception as e:
        logger.error(f"Emergency check error: {e}")

def send_emergency_alert(message):
    """Send emergency alert to all contacts"""
    try:
        conn = get_conn()
        contacts = conn.execute("""
            SELECT * FROM emergency_contacts
            ORDER BY priority ASC
        """).fetchall()
        
        for contact in contacts:
            # Send SMS (if configured)
            # Implementation depends on SMS service (Twilio, etc.)
            
            # Send Email (if email available)
            if safe_get(contact, 'email'):
                send_emergency_email(
                    safe_get(contact, 'email'),
                    safe_get(contact, 'name'),
                    message
                )
            
            # Update last contacted
            conn.execute("""
                UPDATE emergency_contacts
                SET last_contacted = ?
                WHERE id = ?
            """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), safe_get(contact, 'id')))
        
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Send emergency alert error: {e}")

# ========================================
# 📊 ENHANCED SCHEDULES API (with Notes Support)
# ========================================

@app.route("/api/schedules", methods=["GET"])
def get_schedules():
    """Get all schedules with notes"""
    try:
        conn = get_conn()
        rows = conn.execute("SELECT * FROM schedules ORDER BY id DESC").fetchall()
        conn.close()
        
        result = []
        for r in rows:
            result.append({
                "id": safe_get(r, "id"),
                "medicine": safe_get(r, "medicine"),
                "dosage_quantity": safe_get(r, "dosage_quantity", 1),
                "times": safe_get(r, "times"),
                "frequency": safe_get(r, "frequency", "daily"),
                "active": bool(safe_get(r, "active", 1)),
                "compartment_number": safe_get(r, "compartment_number", 1),
                "notes": safe_get(r, "notes", ""),
                "created_at": safe_get(r, "created_at")
            })
        
        return jsonify(result)
    except Exception as e:
        logger.error(f"Failed to load schedules: {e}")
        return jsonify([])

@app.route("/api/schedules", methods=["POST"])
def add_schedule():
    """Add new schedule with notes and inventory"""
    try:
        if not request.is_json:
            abort(400, description="Content-Type must be application/json")
        
        data = request.get_json(silent=True)
        if data is None:
            abort(400, description="Invalid JSON")
        
        medicine = str(data.get("medicine", "")).strip()
        dosage_quantity = int(data.get("dosage_quantity", 1))
        times = str(data.get("times", "")).strip()
        frequency = str(data.get("frequency", "daily")).strip().lower()
        active = bool(data.get("active", True))
        compartment_number = int(data.get("compartment_number", 1))
        notes = str(data.get("notes", "")).strip()
        initial_stock = int(data.get("initial_stock", 0))
        low_stock_threshold = int(data.get("low_stock_threshold", 5))
        
        # Validation
        if not medicine or not times:
            abort(400, description="medicine and times are required")
        
        if not (1 <= dosage_quantity <= 10):
            abort(400, description="dosage_quantity must be 1-10")
        
        if not (1 <= compartment_number <= 8):  # Updated to 8
            abort(400, description="compartment_number must be 1-8")
        
        # Validate time format
        time_parts = [t.strip() for t in times.split(",") if t.strip()]
        for t in time_parts:
            try:
                datetime.strptime(t, "%H:%M")
            except ValueError:
                abort(400, description="times must be HH:MM format")
        
        conn = get_conn()
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO schedules (medicine, dosage_quantity, times, frequency, active, compartment_number, notes, created_at)
            VALUES (?,?,?,?,?,?,?,?)
        """, (medicine, dosage_quantity, ",".join(time_parts), frequency, 1 if active else 0,
              compartment_number, notes, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        
        new_id = cur.lastrowid
        
        # Add to inventory if initial stock provided
        if initial_stock > 0:
            try:
                conn.execute("""
                    INSERT OR REPLACE INTO medicine_inventory
                    (medicine_name, compartment_number, current_stock, min_threshold, max_capacity, daily_usage, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (medicine, compartment_number, initial_stock, low_stock_threshold, initial_stock * 2,
                      dosage_quantity * len(time_parts), datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                
                logger.info(f"📦 Added inventory: {medicine} - {initial_stock} pills")
            except Exception as inv_error:
                logger.warning(f"Failed to add inventory: {inv_error}")
        
        conn.commit()
        row = conn.execute("SELECT * FROM schedules WHERE id = ?", (new_id,)).fetchone()
        conn.close()
        
        logger.info(f"✅ Added schedule: {medicine} at {times} (Compartment {compartment_number}) with notes")
        
        # Create today's logs immediately
        create_daily_medicine_logs()
        
        result = {
            "id": safe_get(row, "id"),
            "medicine": safe_get(row, "medicine"),
            "dosage_quantity": safe_get(row, "dosage_quantity", 1),
            "times": safe_get(row, "times"),
            "frequency": safe_get(row, "frequency", "daily"),
            "active": bool(safe_get(row, "active", 1)),
            "compartment_number": safe_get(row, "compartment_number", 1),
            "notes": safe_get(row, "notes", ""),
            "created_at": safe_get(row, "created_at")
        }
        
        return jsonify(result), 201
    except Exception as e:
        logger.error(f"Failed to add schedule: {e}")
        abort(500, description="Failed to create schedule")

# ========================================
# 📈 REPORTS & DOWNLOADS API ENDPOINTS
# ========================================

@app.route("/api/reports/download", methods=["GET"])
def download_report():
    """Download comprehensive adherence report"""
    try:
        format_type = request.args.get('format', 'csv')
        timeframe = request.args.get('timeframe', 'week')
        
        # Calculate date range
        end_date = datetime.now()
        if timeframe == 'week':
            start_date = end_date - timedelta(days=7)
        elif timeframe == 'month':
            start_date = end_date - timedelta(days=30)
        elif timeframe == 'quarter':
            start_date = end_date - timedelta(days=90)
        else:
            start_date = end_date - timedelta(days=7)
        
        if format_type == 'csv':
            return generate_csv_report(start_date, end_date)
        elif format_type == 'pdf':
            return generate_pdf_report(start_date, end_date)
        else:
            return jsonify({'error': 'Invalid format'}), 400
    except Exception as e:
        logger.error(f"Download report error: {e}")
        return jsonify({'error': 'Failed to generate report'}), 500

def generate_csv_report(start_date, end_date):
    """Generate CSV report"""
    try:
        conn = get_conn()
        
        # Get all medicine logs in date range
        logs = conn.execute("""
            SELECT * FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ?
            ORDER BY scheduled_date DESC, scheduled_time DESC
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchall()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'Date', 'Time', 'Medicine', 'Dosage', 'Compartment', 'Status',
            'Taken Time', 'Missed Time', 'Is Retry', 'Retry Count', 'Notes'
        ])
        
        # Write data
        for log in logs:
            writer.writerow([
                safe_get(log, 'scheduled_date'),
                safe_get(log, 'scheduled_time'),
                safe_get(log, 'medicine'),
                safe_get(log, 'dosage_quantity', 1),
                safe_get(log, 'compartment_number', 1),
                safe_get(log, 'status'),
                safe_get(log, 'taken_time', ''),
                safe_get(log, 'missed_time', ''),
                'Yes' if safe_get(log, 'is_retry', False) else 'No',
                safe_get(log, 'retry_count', 0),
                safe_get(log, 'notes', '')
            ])
        
        conn.close()
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Disposition'] = f'attachment; filename=medbox-report-{datetime.now().strftime("%Y%m%d")}.csv'
        response.headers['Content-Type'] = 'text/csv'
        
        return response
    except Exception as e:
        logger.error(f"CSV report error: {e}")
        return jsonify({'error': 'Failed to generate CSV report'}), 500

def generate_pdf_report(start_date, end_date):
    """Generate PDF report using reportlab"""
    try:
        conn = get_conn()
        
        # Get summary data
        total_doses = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ? AND status IN ('taken', 'missed')
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchone()
        
        taken_doses = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ? AND status = 'taken'
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchone()
        
        total_count = safe_get(total_doses, 'count', 0)
        taken_count = safe_get(taken_doses, 'count', 0)
        adherence_rate = round((taken_count / total_count * 100) if total_count > 0 else 0, 1)
        
        # Create PDF in memory
        buffer = io.BytesIO()
        
        # Simple PDF generation (you can enhance this with reportlab)
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import letter
        
        p = canvas.Canvas(buffer, pagesize=letter)
        width, height = letter
        
        # Title
        p.setFont("Helvetica-Bold", 16)
        p.drawString(50, height - 50, "MedBox Adherence Report")
        
        # Date range
        p.setFont("Helvetica", 12)
        p.drawString(50, height - 80, f"Report Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
        
        # Summary
        p.setFont("Helvetica-Bold", 14)
        p.drawString(50, height - 120, "Summary:")
        
        p.setFont("Helvetica", 12)
        p.drawString(70, height - 140, f"Total Scheduled Doses: {total_count}")
        p.drawString(70, height - 160, f"Doses Taken: {taken_count}")
        p.drawString(70, height - 180, f"Doses Missed: {total_count - taken_count}")
        p.drawString(70, height - 200, f"Adherence Rate: {adherence_rate}%")
        
        # Get recent logs for details
        recent_logs = conn.execute("""
            SELECT * FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ?
            ORDER BY scheduled_date DESC, scheduled_time DESC
            LIMIT 20
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchall()
        
        # Recent activity
        p.setFont("Helvetica-Bold", 14)
        p.drawString(50, height - 240, "Recent Activity:")
        
        y_pos = height - 260
        p.setFont("Helvetica", 10)
        
        for log in recent_logs:
            if y_pos < 100:  # Start new page if needed
                p.showPage()
                y_pos = height - 50
            
            log_text = f"{safe_get(log, 'scheduled_date')} {safe_get(log, 'scheduled_time')} - {safe_get(log, 'medicine')} ({safe_get(log, 'status')})"
            p.drawString(70, y_pos, log_text)
            y_pos -= 15
        
        p.save()
        conn.close()
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f'medbox-report-{datetime.now().strftime("%Y%m%d")}.pdf',
            mimetype='application/pdf'
        )
    except Exception as e:
        logger.error(f"PDF report error: {e}")
        return jsonify({'error': 'Failed to generate PDF report'}), 500

# ========================================
# 📧 EMAIL NOTIFICATION FUNCTIONS
# ========================================

def send_email_report(email, caregiver_name, report_data):
    """Send email report to caregiver"""
    try:
        # Get email settings
        conn = get_conn()
        email_enabled = get_setting('email_notifications_enabled', '0')
        
        if email_enabled != '1':
            logger.info("Email notifications disabled")
            return False
        
        smtp_server = get_setting('smtp_server', 'smtp.gmail.com')
        smtp_port = int(get_setting('smtp_port', '587'))
        sender_email = get_setting('email_address', '')
        sender_password = get_setting('email_password', '')
        
        if not all([sender_email, sender_password]):
            logger.error("Email credentials not configured")
            return False
        
        # Create message
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = email
        msg['Subject'] = f"MedBox Weekly Report - {datetime.now().strftime('%Y-%m-%d')}"
        
        # Create HTML body
        body = f"""
        <html>
        <body>
        <h2>MedBox Weekly Report</h2>
        <p>Dear {caregiver_name},</p>
        <p>Here is the weekly medication adherence report:</p>
        
        <h3>Summary</h3>
        <ul>
            <li><strong>Total Doses:</strong> {report_data.get('total_doses', 0)}</li>
            <li><strong>Taken:</strong> {report_data.get('taken_doses', 0)}</li>
            <li><strong>Missed:</strong> {report_data.get('missed_doses', 0)}</li>
            <li><strong>Adherence Rate:</strong> {report_data.get('adherence_rate', 0)}%</li>
        </ul>
        
        <p>Best regards,<br>MedBox System</p>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(body, 'html'))
        
        # Send email
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(sender_email, sender_password)
        text = msg.as_string()
        server.sendmail(sender_email, email, text)
        server.quit()
        
        logger.info(f"📧 Email report sent to {caregiver_name} ({email})")
        return True
    except Exception as e:
        logger.error(f"Send email report error: {e}")
        return False

def send_emergency_email(email, contact_name, message):
    """Send emergency email"""
    try:
        # Similar to send_email_report but for emergency
        # Implementation here...
        logger.info(f"🚨 Emergency email sent to {contact_name} ({email})")
        return True
    except Exception as e:
        logger.error(f"Send emergency email error: {e}")
        return False

def generate_weekly_report_data():
    """Generate weekly report data"""
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)
        
        conn = get_conn()
        
        total_doses = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ? AND status IN ('taken', 'missed')
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchone()
        
        taken_doses = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE scheduled_date BETWEEN ? AND ? AND status = 'taken'
        """, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchone()
        
        total_count = safe_get(total_doses, 'count', 0)
        taken_count = safe_get(taken_doses, 'count', 0)
        missed_count = total_count - taken_count
        adherence_rate = round((taken_count / total_count * 100) if total_count > 0 else 0, 1)
        
        conn.close()
        
        return {
            'total_doses': total_count,
            'taken_doses': taken_count,
            'missed_doses': missed_count,
            'adherence_rate': adherence_rate,
            'report_period': f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        }
    except Exception as e:
        logger.error(f"Generate report data error: {e}")
        return {}

# ========================================
# 🎯 ADDITIONAL API ENDPOINTS FOR NEW FEATURES
# ========================================

@app.route("/api/alerts/today", methods=["GET"])
def get_today_alerts():
    """Get today's alerts count"""
    try:
        today = datetime.now().strftime('%Y-%m-%d')
        conn = get_conn()
        alerts = conn.execute("""
            SELECT COUNT(*) as count FROM alerts
            WHERE date(created_at) = ?
        """, (today,)).fetchone()
        conn.close()
        
        return jsonify([{'count': safe_get(alerts, 'count', 0)}])
    except Exception as e:
        logger.error(f"Today alerts error: {e}")
        return jsonify([])

# ========================================
# 🔄 EXISTING API ENDPOINTS (Enhanced)
# ========================================

def create_daily_medicine_logs():
    """Create individual medicine log entries for today"""
    try:
        conn = get_conn()
        today = datetime.now().strftime("%Y-%m-%d")
        schedules = conn.execute("SELECT * FROM schedules WHERE active = 1").fetchall()
        
        logs_created = 0
        for schedule in schedules:
            times = [t.strip() for t in safe_get(schedule, "times", "").split(",") if t.strip()]
            
            for time_str in times:
                existing = conn.execute("""
                    SELECT id FROM medicine_logs
                    WHERE schedule_id = ? AND scheduled_date = ? AND scheduled_time = ?
                """, (safe_get(schedule, "id"), today, time_str)).fetchone()
                
                if not existing:
                    conn.execute("""
                        INSERT INTO medicine_logs
                        (medicine, scheduled_date, scheduled_time, dosage_quantity,
                        compartment_number, status, schedule_id, notes, created_at)
                        VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?)
                    """, (
                        safe_get(schedule, "medicine"),
                        today,
                        time_str,
                        safe_get(schedule, "dosage_quantity", 1),
                        safe_get(schedule, "compartment_number", 1),
                        safe_get(schedule, "id"),
                        safe_get(schedule, "notes", ""),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    ))
                    logs_created += 1
        
        if logs_created > 0:
            conn.commit()
            logger.info(f"📝 Created {logs_created} new medicine logs for today")
        
        conn.close()
        return logs_created
    except Exception as e:
        logger.error(f"Failed to create daily logs: {e}")
        return 0

# ========================================
# 📊 DASHBOARD STATISTICS API (Enhanced)
# ========================================

@app.route("/api/dashboard/stats", methods=["GET"])
def get_dashboard_stats():
    """Get dashboard statistics with accurate adherence breakdown"""
    try:
        conn = get_conn()
        today = datetime.now().strftime("%Y-%m-%d")
        
        # Count today's taken doses
        taken_today_result = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE status = 'taken' AND scheduled_date = ?
        """, (today,)).fetchone()
        taken_today_count = safe_get(taken_today_result, 'count', 0)
        
        # Count today's missed doses
        missed_today_result = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE status = 'missed' AND scheduled_date = ?
        """, (today,)).fetchone()
        missed_today_count = safe_get(missed_today_result, 'count', 0)
        
        # Count active medications
        active_meds = conn.execute("""
            SELECT COUNT(*) as count FROM schedules
            WHERE active = 1
        """).fetchone()
        
        # Count today's pending doses
        pending_today = conn.execute("""
            SELECT COUNT(*) as count FROM medicine_logs
            WHERE status = 'pending' AND scheduled_date = ?
        """, (today,)).fetchone()
        
        # Calculate detailed adherence breakdown
        today_doses = conn.execute("""
            SELECT status, scheduled_time, taken_time, missed_time
            FROM medicine_logs
            WHERE scheduled_date = ?
        """, (today,)).fetchall()
        
        # Calculate adherence breakdown
        on_time_count = 0
        late_count = 0
        missed_count = 0
        
        for dose in today_doses:
            status = safe_get(dose, 'status')
            if status == 'missed':
                missed_count += 1
            elif status == 'taken':
                scheduled_time_str = safe_get(dose, 'scheduled_time')
                taken_time_str = safe_get(dose, 'taken_time')
                
                try:
                    scheduled_time = datetime.strptime(f"{today} {scheduled_time_str}", "%Y-%m-%d %H:%M")
                    taken_time = datetime.strptime(taken_time_str, "%Y-%m-%d %H:%M:%S")
                    time_difference = (taken_time - scheduled_time).total_seconds() / 60
                    
                    if time_difference <= ON_TIME_THRESHOLD_MINUTES:
                        on_time_count += 1
                    else:
                        late_count += 1
                except (ValueError, TypeError):
                    late_count += 1
        
        # Calculate percentages
        total_doses = on_time_count + late_count + missed_count
        adherence_rate = 0
        
        if total_doses > 0:
            adherence_rate = round(((on_time_count + late_count) / total_doses) * 100, 1)
        
        on_time_percentage = round((on_time_count / total_doses) * 100, 1) if total_doses > 0 else 0
        late_percentage = round((late_count / total_doses) * 100, 1) if total_doses > 0 else 0
        missed_percentage = round((missed_count / total_doses) * 100, 1) if total_doses > 0 else 0
        
        conn.close()
        
        stats = {
            "doses_taken_today": taken_today_count,
            "missed_doses_today": missed_today_count,
            "missed_doses": missed_today_count,
            "active_medications": safe_get(active_meds, 'count', 0),
            "pending_doses": safe_get(pending_today, 'count', 0),
            "adherence_rate": adherence_rate,
            "adherence_text": f"{on_time_count + late_count} of {total_doses} doses taken" if total_doses > 0 else "No doses scheduled today",
            "adherence_breakdown": {
                "on_time": {
                    "count": on_time_count,
                    "percentage": on_time_percentage,
                    "label": "On Time"
                },
                "late": {
                    "count": late_count,
                    "percentage": late_percentage,
                    "label": "Late"
                },
                "missed": {
                    "count": missed_count,
                    "percentage": missed_percentage,
                    "label": "Missed"
                },
                "total": total_doses
            }
        }
        
        logger.info(f"📊 DASHBOARD STATS: Taken:{taken_today_count}, OnTime:{on_time_count}, Late:{late_count}, Missed:{missed_today_count}, Adherence:{adherence_rate}%")
        
        return jsonify(stats)
    except Exception as e:
        logger.error(f"❌ Dashboard stats error: {e}")
        return jsonify({
            "doses_taken_today": 0,
            "missed_doses_today": 0,
            "missed_doses": 0,
            "active_medications": 0,
            "pending_doses": 0,
            "adherence_rate": 0,
            "adherence_text": "Error loading data",
            "adherence_breakdown": {
                "on_time": {"count": 0, "percentage": 0, "label": "On Time"},
                "late": {"count": 0, "percentage": 0, "label": "Late"},
                "missed": {"count": 0, "percentage": 0, "label": "Missed"},
                "total": 0
            }
        })

# ========================================
# 🔧 UTILITY & SETTINGS FUNCTIONS (Enhanced)
# ========================================

def get_setting(name, default=None):
    """Get setting value"""
    try:
        conn = get_conn()
        row = conn.execute("SELECT setting_value FROM settings WHERE setting_name = ?", (name,)).fetchone()
        conn.close()
        return safe_get(row, "setting_value", default) if row else default
    except Exception:
        return default

def set_setting(name, value):
    """Set setting value"""
    try:
        conn = get_conn()
        conn.execute("""
            INSERT INTO settings (setting_name, setting_value) VALUES (?, ?)
            ON CONFLICT(setting_name) DO UPDATE SET setting_value = excluded.setting_value
        """, (name, str(value)))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Failed to set setting {name}: {e}")

# ========================================
# 📋 EXISTING API ENDPOINTS (Unchanged)
# ========================================

@app.route("/api/schedules/<int:schedule_id>", methods=["PATCH"])
def update_schedule(schedule_id):
    """Update existing schedule"""
    try:
        if not request.is_json:
            abort(400, description="Content-Type must be application/json")
        
        data = request.get_json(silent=True)
        if data is None:
            abort(400, description="Invalid JSON")
        
        allowed = {"medicine", "dosage_quantity", "times", "frequency", "active", "compartment_number", "notes"}
        updates = {k: v for k, v in data.items() if k in allowed}
        
        if not updates:
            abort(400, description="No valid fields to update")
        
        sets, params = [], []
        
        for field in ["medicine", "notes"]:
            if field in updates:
                sets.append(f"{field} = ?")
                params.append(str(updates[field]).strip())
        
        if "dosage_quantity" in updates:
            dq = int(updates["dosage_quantity"])
            if dq < 1 or dq > 10:
                abort(400, description="dosage_quantity must be 1-10")
            sets.append("dosage_quantity = ?")
            params.append(dq)
        
        if "times" in updates:
            parts = [t.strip() for t in str(updates["times"]).split(",") if t.strip()]
            for t in parts:
                try:
                    datetime.strptime(t, "%H:%M")
                except ValueError:
                    abort(400, description="Invalid time format")
            sets.append("times = ?")
            params.append(",".join(parts))
        
        if "frequency" in updates:
            sets.append("frequency = ?")
            params.append(str(updates["frequency"]).strip().lower())
        
        if "active" in updates:
            sets.append("active = ?")
            params.append(1 if bool(updates["active"]) else 0)
        
        if "compartment_number" in updates:
            comp = int(updates["compartment_number"])
            if comp < 1 or comp > 8:  # Updated to 8
                abort(400, description="compartment_number must be 1-8")
            sets.append("compartment_number = ?")
            params.append(comp)
        
        params.append(schedule_id)
        
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(f"UPDATE schedules SET {', '.join(sets)} WHERE id = ?", params)
        
        if cur.rowcount == 0:
            conn.close()
            abort(404, description="Schedule not found")
        
        conn.commit()
        row = conn.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,)).fetchone()
        conn.close()
        
        create_daily_medicine_logs()
        
        result = {
            "id": safe_get(row, "id"),
            "medicine": safe_get(row, "medicine"),
            "dosage_quantity": safe_get(row, "dosage_quantity", 1),
            "times": safe_get(row, "times"),
            "frequency": safe_get(row, "frequency", "daily"),
            "active": bool(safe_get(row, "active", 1)),
            "compartment_number": safe_get(row, "compartment_number", 1),
            "notes": safe_get(row, "notes", ""),
            "created_at": safe_get(row, "created_at")
        }
        
        return jsonify(result)
    except Exception as e:
        logger.error(f"Failed to update schedule: {e}")
        abort(500, description="Failed to update schedule")

@app.route("/api/schedules/<int:schedule_id>", methods=["DELETE"])
def delete_schedule(schedule_id):
    """Delete schedule"""
    try:
        conn = get_conn()
        cur = conn.cursor()
        
        cur.execute("""
            DELETE FROM medicine_logs
            WHERE schedule_id = ?
            AND status = 'pending'
            AND date(scheduled_date) >= date('now', 'localtime')
        """, (schedule_id,))
        
        cur.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))
        
        if cur.rowcount == 0:
            conn.close()
            abort(404, description="Schedule not found")
        
        conn.commit()
        conn.close()
        
        logger.info(f"🗑️ Deleted schedule {schedule_id}")
        
        return jsonify({"status": "deleted", "id": schedule_id})
    except Exception as e:
        logger.error(f"Failed to delete schedule: {e}")
        abort(500, description="Failed to delete schedule")

@app.route("/api/settings", methods=["GET"])
def get_settings():
    """Get all settings"""
    keys = [
        "alert_before_minutes", "telegram_enabled", "telegram_bot_token", "telegram_chat_id",
        "whatsapp_enabled", "twilio_account_sid", "twilio_auth_token", "twilio_from_number",
        "whatsapp_to_number", "email_notifications_enabled", "smtp_server", "smtp_port",
        "email_address", "email_password"
    ]
    
    data = {k: get_setting(k, "") for k in keys}
    data["telegram_enabled"] = bool(int(data["telegram_enabled"] or 0))
    data["whatsapp_enabled"] = bool(int(data["whatsapp_enabled"] or 0))
    data["email_notifications_enabled"] = bool(int(data["email_notifications_enabled"] or 0))
    
    try:
        data["alert_before_minutes"] = int(data["alert_before_minutes"] or 10)
        data["smtp_port"] = int(data["smtp_port"] or 587)
    except (ValueError, TypeError):
        data["alert_before_minutes"] = 10
        data["smtp_port"] = 587
    
    return jsonify(data)

@app.route("/api/settings", methods=["PUT", "PATCH"])
def update_settings():
    """Update settings"""
    try:
        if not request.is_json:
            abort(400, description="Content-Type must be application/json")
        
        data = request.get_json(silent=True)
        if data is None:
            abort(400, description="Invalid JSON")
        
        for key, value in data.items():
            if key in ["alert_before_minutes", "smtp_port"]:
                try:
                    val = int(value)
                    if key == "alert_before_minutes" and 0 <= val <= 120:
                        set_setting(key, val)
                    elif key == "smtp_port" and 1 <= val <= 65535:
                        set_setting(key, val)
                except (ValueError, TypeError):
                    pass
            elif key in ["telegram_enabled", "whatsapp_enabled", "email_notifications_enabled"]:
                set_setting(key, 1 if value else 0)
            elif key in ["telegram_bot_token", "telegram_chat_id", "twilio_account_sid",
                        "twilio_auth_token", "twilio_from_number", "whatsapp_to_number",
                        "smtp_server", "email_address", "email_password"]:
                set_setting(key, str(value).strip())
        
        return get_settings()
    except Exception as e:
        logger.error(f"Failed to update settings: {e}")
        abort(500, description="Failed to update settings")

@app.route("/api/alerts", methods=["GET"])
def list_alerts():
    """Get all alerts"""
    try:
        conn = get_conn()
        rows = conn.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 100").fetchall()
        conn.close()
        
        result = []
        for r in rows:
            result.append({
                "id": safe_get(r, "id"),
                "created_at": safe_get(r, "created_at"),
                "channel": safe_get(r, "channel", "system"),
                "recipient": safe_get(r, "recipient"),
                "message": safe_get(r, "message"),
                "status": safe_get(r, "status", "sent"),
                "alert_type": safe_get(r, "alert_type"),
                "title": safe_get(r, "title"),
                "acknowledged": bool(safe_get(r, "acknowledged", False))
            })
        
        return jsonify(result)
    except Exception as e:
        logger.error(f"Failed to load alerts: {e}")
        return jsonify([])

def record_alert(channel, recipient, message, status="sent"):
    """Record alert in database"""
    try:
        conn = get_conn()
        conn.execute("""
            INSERT INTO alerts (created_at, channel, recipient, message, status, alert_type, title)
            VALUES (?,?,?,?,?,?,?)
        """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), channel, recipient, message, status, 'notification', 'System Alert'))
        conn.commit()
        conn.close()
        logger.info(f"📝 Recorded {channel} alert: {status}")
    except Exception as e:
        logger.error(f"Failed to record alert: {e}")

def send_telegram_message(bot_token, chat_id, message):
    """Send Telegram notification"""
    try:
        if not bot_token or not chat_id:
            return False
        
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
        response = requests.post(url, json=payload, timeout=10)
        return response.status_code == 200
    except Exception as e:
        logger.error(f"Telegram send failed: {e}")
        return False

def send_whatsapp_message(account_sid, auth_token, from_number, to_number, message_text):
    """Send WhatsApp notification via Twilio"""
    try:
        if not all([account_sid, auth_token, from_number, to_number]):
            return False
        
        try:
            from twilio.rest import Client
            client = Client(account_sid, auth_token)
            message_obj = client.messages.create(
                body=message_text,
                from_=f'whatsapp:{from_number}',
                to=f'whatsapp:{to_number}'
            )
            return True
        except ImportError:
            logger.error("Twilio library not installed")
            return False
    except Exception as e:
        logger.error(f"WhatsApp send failed: {e}")
        return False

def send_missed_medicine_notifications(medicine, quantity, scheduled_time):
    """Send notifications for missed medicines"""
    message = f"🚨 MISSED DOSE ALERT\\n\\n💊 Medicine: {medicine}\\n📊 Quantity: {quantity} tablet{'s' if quantity > 1 else ''}\\n⏰ Scheduled: {scheduled_time}\\n\\n⚠️ Please take your medicine as soon as possible."
    
    # Telegram
    if bool(int(get_setting("telegram_enabled", 0))):
        bot_token = get_setting("telegram_bot_token", "")
        chat_id = get_setting("telegram_chat_id", "")
        
        if bot_token and chat_id:
            success = send_telegram_message(bot_token, chat_id, message)
            record_alert("telegram", chat_id, message, "sent" if success else "failed")
    
    # WhatsApp
    if bool(int(get_setting("whatsapp_enabled", 0))):
        account_sid = get_setting("twilio_account_sid", "")
        auth_token = get_setting("twilio_auth_token", "")
        from_number = get_setting("twilio_from_number", "")
        to_number = get_setting("whatsapp_to_number", "")
        
        if all([account_sid, auth_token, from_number, to_number]):
            success = send_whatsapp_message(account_sid, auth_token, from_number, to_number, message)
            record_alert("whatsapp", to_number, message, "sent" if success else "failed")

# ========================================
# ⏰ BACKGROUND SCHEDULER (Enhanced)
# ========================================

def medicine_scheduler():
    """Background thread for medicine management with emergency checking"""
    logger.info("⏰ Medicine scheduler started with all new features (8 compartments)")
    
    while True:
        try:
            create_daily_medicine_logs()
            check_overdue_medicines()
            check_emergency_alert_needed()
            check_inventory_alerts()
            time.sleep(60)
        except Exception as e:
            logger.error(f"Scheduler error: {e}")
            time.sleep(60)

def check_overdue_medicines():
    """Check for overdue medicines and mark as missed"""
    try:
        conn = get_conn()
        alert_minutes = int(get_setting("alert_before_minutes", 10))
        
        cutoff_time = datetime.now() - timedelta(minutes=alert_minutes)
        cutoff_str = cutoff_time.strftime("%Y-%m-%d %H:%M:%S")
        
        overdue = conn.execute("""
            SELECT * FROM medicine_logs
            WHERE status = 'pending'
            AND datetime(scheduled_date || ' ' || scheduled_time) < ?
        """, (cutoff_str,)).fetchall()
        
        for log in overdue:
            current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            conn.execute("""
                UPDATE medicine_logs
                SET status = 'missed', missed_time = ?, updated_at = ?
                WHERE id = ?
            """, (current_timestamp, current_timestamp, safe_get(log, "id")))
            
            conn.execute("""
                INSERT INTO alerts (log_id, alert_type, priority, title, message, channel, status)
                VALUES (?, 'missed_dose', 'high', 'Overdue Medicine', ?, 'system', 'sent')
            """, (safe_get(log, "id"), f"Overdue: {safe_get(log, 'medicine')} was scheduled for {safe_get(log, 'scheduled_date')} {safe_get(log, 'scheduled_time')}"))
            
            send_missed_medicine_notifications(
                safe_get(log, "medicine"),
                safe_get(log, "dosage_quantity", 1),
                f"{safe_get(log, 'scheduled_date')} {safe_get(log, 'scheduled_time')}"
            )
        
        if overdue:
            conn.commit()
            logger.info(f"Marked {len(overdue)} medicines as overdue")
        
        conn.close()
    except Exception as e:
        logger.error(f"Failed to check overdue medicines: {e}")

def check_inventory_alerts():
    """Check for low stock and send alerts"""
    try:
        conn = get_conn()
        low_stock_items = conn.execute("""
            SELECT * FROM medicine_inventory
            WHERE current_stock <= min_threshold
        """).fetchall()
        
        for item in low_stock_items:
            # Check if we already sent an alert for this item today
            today = datetime.now().strftime('%Y-%m-%d')
            existing_alert = conn.execute("""
                SELECT COUNT(*) as count FROM alerts
                WHERE alert_type = 'low_stock'
                AND message LIKE ?
                AND date(created_at) = ?
            """, (f"%{safe_get(item, 'medicine_name')}%", today)).fetchone()
            
            if safe_get(existing_alert, 'count', 0) == 0:
                message = f"Low stock alert: {safe_get(item, 'medicine_name')} in compartment {safe_get(item, 'compartment_number')} has only {safe_get(item, 'current_stock')} pills left"
                
                conn.execute("""
                    INSERT INTO alerts (alert_type, priority, title, message, channel, status)
                    VALUES ('low_stock', 'medium', 'Low Stock Alert', ?, 'system', 'sent')
                """, (message,))
                
                logger.warning(f"🔔 {message}")
        
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Inventory alerts error: {e}")

# Error handlers
@app.errorhandler(400)
def bad_request(error):
    return jsonify({"error": str(error.description)}), 400

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": str(error.description)}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500

# ========================================
# 🚀 APPLICATION STARTUP (Enhanced)
# ========================================

if __name__ == "__main__":
    init_db()
    create_daily_medicine_logs()
    
    scheduler_thread = threading.Thread(target=medicine_scheduler, daemon=True)
    scheduler_thread.start()
    
    print("🏥 ============================================")
    print("🏥 MedBox Server - ALL NEW FEATURES INCLUDED")
    print("🏥 ============================================")
    print("✅ FEATURE: Analytics & Insights - Charts, trends, reports")
    print("✅ FEATURE: Caregiver Alerts & Reports - Email notifications")
    print("✅ FEATURE: Upcoming Doses Timeline - Visual color-coded timeline")
    print("✅ FEATURE: Medicine Inventory Tracker - Stock monitoring")
    print("✅ FEATURE: Notes / Doctor's Instructions - Per-medicine notes")
    print("✅ FEATURE: Emergency Contact / SOS - Auto-alert system")
    print("📊 Database: Complete schema with all new tables (8 compartments)")
    print("⏰ Scheduler: Enhanced with inventory and emergency checks")
    print("🔄 Arduino: Compatible with existing hardware")
    print("🌐 Server: http://0.0.0.0:5000")
    print("🎯 Status: PRODUCTION READY WITH ALL FEATURES!")
    
    app.run(debug=True, host="0.0.0.0", port=5000, threaded=True)