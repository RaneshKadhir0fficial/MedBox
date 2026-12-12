const mongoose = require('mongoose');

const deviceSchema = new mongoose.Schema({
  user: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'User',
    required: true
  },
  deviceId: {
    type: String,
    required: true,
    unique: true
  },
  name: {
    type: String,
    default: 'Medicine Reminder Device'
  },
  status: {
    type: String,
    enum: ['online', 'offline'],
    default: 'offline'
  },
  batteryLevel: {
    type: Number,
    min: 0,
    max: 100,
    default: 100
  },
  lastSynced: {
    type: Date,
    default: Date.now
  },
  firmwareVersion: {
    type: String,
    default: '1.0.0'
  }
}, {
  timestamps: true
});

module.exports = mongoose.model('Device', deviceSchema);