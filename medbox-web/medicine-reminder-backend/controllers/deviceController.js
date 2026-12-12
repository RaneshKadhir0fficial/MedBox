const Device = require('../models/Device');

// Get device for a user
exports.getDevice = async (req, res) => {
  try {
    const device = await Device.findOne({ user: req.user._id });
    
    if (!device) {
      return res.status(404).json({ message: 'Device not found' });
    }
    
    res.json(device);
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Register a new device
exports.registerDevice = async (req, res) => {
  try {
    const { deviceId, name } = req.body;
    
    // Check if device already exists
    const existingDevice = await Device.findOne({ deviceId });
    if (existingDevice) {
      return res.status(400).json({ message: 'Device already registered' });
    }
    
    const device = await Device.create({
      user: req.user._id,
      deviceId,
      name,
      status: 'online'
    });
    
    res.status(201).json(device);
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Update device status (for ESP32 to call)
exports.updateDeviceStatus = async (req, res) => {
  try {
    const { deviceId, status, batteryLevel, firmwareVersion } = req.body;
    
    const device = await Device.findOneAndUpdate(
      { deviceId },
      {
        status,
        batteryLevel,
        firmwareVersion,
        lastSynced: new Date()
      },
      { new: true }
    );
    
    if (!device) {
      return res.status(404).json({ message: 'Device not found' });
    }
    
    res.json(device);
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Sync medicine schedule to device (for ESP32 to call)
exports.syncSchedule = async (req, res) => {
  try {
    const { deviceId } = req.body;
    
    const device = await Device.findOne({ deviceId }).populate('user');
    if (!device) {
      return res.status(404).json({ message: 'Device not found' });
    }
    
    // Get active medicines for the user
    const medicines = await Medicine.find({
      user: device.user._id,
      isActive: true
    });
    
    // Format schedule for device consumption
    const schedule = medicines.flatMap(medicine => 
      medicine.schedule.map(s => ({
        medicineId: medicine._id.toString(),
        name: medicine.name,
        dosage: medicine.dosage,
        time: s.time,
        days: s.days
      }))
    );
    
    res.json({
      success: true,
      schedule,
      user: {
        name: device.user.name,
        email: device.user.email
      }
    });
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};