const express = require('express');
const { getDevice, registerDevice, updateDeviceStatus, syncSchedule } = require('../controllers/deviceController');
const { protect } = require('../middleware/auth');

const router = express.Router();

router.use(protect);

router.get('/', getDevice);
router.post('/register', registerDevice);
router.post('/status', updateDeviceStatus);
router.post('/sync', syncSchedule);

module.exports = router;