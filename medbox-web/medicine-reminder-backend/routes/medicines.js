const express = require('express');
const { 
  getMedicines, 
  getMedicine, 
  createMedicine, 
  updateMedicine, 
  deleteMedicine,
  acknowledgeDose
} = require('../controllers/medicineController');
const { protect } = require('../middleware/auth');

const router = express.Router();

router.use(protect);

router.route('/')
  .get(getMedicines)
  .post(createMedicine);

router.route('/:id')
  .get(getMedicine)
  .put(updateMedicine)
  .delete(deleteMedicine);

router.put('/:logId/acknowledge', acknowledgeDose);

module.exports = router;