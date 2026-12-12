const Log = require('../models/Log');

// Get all logs for a user
exports.getLogs = async (req, res) => {
  try {
    const { page = 1, limit = 10, status } = req.query;
    
    const query = { user: req.user._id };
    if (status) query.status = status;
    
    const logs = await Log.find(query)
      .populate('medicine', 'name dosage')
      .sort({ scheduledTime: -1 })
      .limit(limit * 1)
      .skip((page - 1) * limit);
    
    const count = await Log.countDocuments(query);
    
    res.json({
      logs,
      totalPages: Math.ceil(count / limit),
      currentPage: page,
      total: count
    });
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Get stats for dashboard
exports.getStats = async (req, res) => {
  try {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    
    const tomorrow = new Date(today);
    tomorrow.setDate(tomorrow.getDate() + 1);
    
    // Count doses for today
    const todaysDoses = await Log.countDocuments({
      user: req.user._id,
      scheduledTime: {
        $gte: today,
        $lt: tomorrow
      }
    });
    
    // Count taken doses for today
    const takenDoses = await Log.countDocuments({
      user: req.user._id,
      scheduledTime: {
        $gte: today,
        $lt: tomorrow
      },
      status: 'taken'
    });
    
    // Count upcoming doses for today
    const upcomingDoses = await Log.countDocuments({
      user: req.user._id,
      scheduledTime: {
        $gte: new Date(),
        $lt: tomorrow
      },
      status: 'scheduled'
    });
    
    // Count missed doses for today
    const missedDoses = await Log.countDocuments({
      user: req.user._id,
      scheduledTime: {
        $gte: today,
        $lt: new Date()
      },
      status: 'scheduled'
    });
    
    res.json({
      todaysDoses,
      takenDoses,
      upcomingDoses,
      missedDoses
    });
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};