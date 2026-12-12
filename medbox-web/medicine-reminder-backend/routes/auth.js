const express = require('express');
const { 
  register, 
  login, 
  getMe, 
  updateProfile, 
  updateNotificationSettings 
} = require('../controllers/authController');
const { protect } = require('../middleware/auth');

const router = express.Router();

router.post('/register', register);
router.post('/login', login);
router.get('/me', protect, getMe);
router.put('/profile', protect, updateProfile);
router.put('/notifications', protect, updateNotificationSettings);

module.exports = router;