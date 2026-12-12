const express = require('express');
const { getLogs, getStats } = require('../controllers/logController');
const { protect } = require('../middleware/auth');

const router = express.Router();

router.use(protect);

router.get('/', getLogs);
router.get('/stats', getStats);

module.exports = router;