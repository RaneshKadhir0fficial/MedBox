const User = require('../models/User');
const jwt = require('jsonwebtoken');

// Get JWT secret from environment variable with a fallback
const jwtSecret = process.env.JWT_SECRET || 'fallback_secret_for_development_only';
const jwtExpire = process.env.JWT_EXPIRE || '7d';

const createToken = (id) => {
  return jwt.sign({ id }, jwtSecret, {
    expiresIn: jwtExpire,
  });
};

// Register user
exports.register = async (req, res) => {
  try {
    const { name, email, password, role, phone } = req.body;

    // Check if user exists
    const userExists = await User.findOne({ email });
    if (userExists) {
      return res.status(400).json({ message: 'User already exists' });
    }

    // Create user
    const user = await User.create({
      name,
      email,
      password,
      role,
      phone
    });

    if (user) {
      const token = createToken(user._id);
      
      res.status(201).json({
        _id: user._id,
        name: user.name,
        email: user.email,
        role: user.role,
        phone: user.phone,
        token
      });
    }
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Login user
exports.login = async (req, res) => {
  try {
    const { email, password } = req.body;

    // Check if user exists and password is correct
    const user = await User.findOne({ email }).select('+password');
    
    if (user && (await user.correctPassword(password, user.password))) {
      const token = createToken(user._id);
      
      res.json({
        _id: user._id,
        name: user.name,
        email: user.email,
        role: user.role,
        phone: user.phone,
        token
      });
    } else {
      res.status(401).json({ message: 'Invalid email or password' });
    }
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Get current user
exports.getMe = async (req, res) => {
  try {
    const user = await User.findById(req.user._id);
    
    res.json({
      _id: user._id,
      name: user.name,
      email: user.email,
      role: user.role,
      phone: user.phone,
      notificationPreferences: user.notificationPreferences,
      reminderDelay: user.reminderDelay
    });
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Update user profile
exports.updateProfile = async (req, res) => {
  try {
    const user = await User.findById(req.user._id);
    
    if (user) {
      user.name = req.body.name || user.name;
      user.email = req.body.email || user.email;
      user.phone = req.body.phone || user.phone;
      
      if (req.body.password) {
        user.password = req.body.password;
      }
      
      const updatedUser = await user.save();
      
      res.json({
        _id: updatedUser._id,
        name: updatedUser.name,
        email: updatedUser.email,
        role: updatedUser.role,
        phone: updatedUser.phone
      });
    } else {
      res.status(404).json({ message: 'User not found' });
    }
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};

// Update notification settings
exports.updateNotificationSettings = async (req, res) => {
  try {
    const user = await User.findById(req.user._id);
    
    if (user) {
      user.notificationPreferences = {
        email: req.body.email !== undefined ? req.body.email : user.notificationPreferences.email,
        sms: req.body.sms !== undefined ? req.body.sms : user.notificationPreferences.sms,
        push: req.body.push !== undefined ? req.body.push : user.notificationPreferences.push
      };
      
      user.reminderDelay = req.body.reminderDelay || user.reminderDelay;
      
      const updatedUser = await user.save();
      
      res.json({
        notificationPreferences: updatedUser.notificationPreferences,
        reminderDelay: updatedUser.reminderDelay
      });
    } else {
      res.status(404).json({ message: 'User not found' });
    }
  } catch (error) {
    res.status(500).json({ message: error.message });
  }
};