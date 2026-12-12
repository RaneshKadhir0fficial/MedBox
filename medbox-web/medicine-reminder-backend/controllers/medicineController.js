const Medicine = require('../models/Medicine');
const Log = require('../models/Log');
const Notification = require('../models/Notification');

// Get all medicines for a user
exports.getMedicines = async (req, res) => {
  try {
    const medicines = await Medicine.find({ user: req.user._id }).sort({ createdAt: -1 });
    res.json(medicines);
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Get a single medicine
exports.getMedicine = async (req, res) => {
  try {
    const medicine = await Medicine.findOne({ 
      _id: req.params.id, 
      user: req.user._id 
    });
    
    if (!medicine) {
      return res.status(404).json({ message: 'Medicine not found' });
    }
    
    res.json(medicine);
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Create a new medicine
exports.createMedicine = async (req, res) => {
  try {
    const { name, dosage, schedule, notes } = req.body;
    
    const medicine = await Medicine.create({
      user: req.user._id,
      name,
      dosage,
      schedule,
      notes
    });
    
    // Create initial logs for the medicine schedule
    for (const s of schedule) {
      for (const day of s.days) {
        // This would be expanded to create actual scheduled logs
        // based on the day and time pattern
      }
    }
    
    res.status(201).json(medicine);
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Update a medicine
exports.updateMedicine = async (req, res) => {
  try {
    const { name, dosage, schedule, isActive, notes } = req.body;
    
    const medicine = await Medicine.findOneAndUpdate(
      { _id: req.params.id, user: req.user._id },
      { name, dosage, schedule, isActive, notes },
      { new: true, runValidators: true }
    );
    
    if (!medicine) {
      return res.status(404).json({ message: 'Medicine not found' });
    }
    
    res.json(medicine);
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Delete a medicine
exports.deleteMedicine = async (req, res) => {
  try {
    const medicine = await Medicine.findOneAndDelete({ 
      _id: req.params.id, 
      user: req.user._id 
    });
    
    if (!medicine) {
      return res.status(404).json({ message: 'Medicine not found' });
    }
    
    // Also delete related logs
    await Log.deleteMany({ medicine: req.params.id });
    
    res.json({ message: 'Medicine removed' });
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Acknowledge a dose
exports.acknowledgeDose = async (req, res) => {
  try {
    const { logId } = req.params;
    
    const log = await Log.findOneAndUpdate(
      { _id: logId, user: req.user._id },
      { 
        takenTime: new Date(),
        status: 'taken'
      },
      { new: true }
    ).populate('medicine');
    
    if (!log) {
      return res.status(404).json({ message: 'Log entry not found' });
    }
    
    // Create a notification for the acknowledged dose
    await Notification.create({
      user: req.user._id,
      type: 'dose_taken',
      title: 'Dose Taken',
      message: `You've taken ${log.medicine.name} (${log.medicine.dosage})`,
      relatedEntity: logId,
      relatedEntityModel: 'Log'
    });
    
    res.json(log);
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};