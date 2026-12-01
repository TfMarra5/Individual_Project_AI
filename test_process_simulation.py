import unittest

from process_simulation import ProcessSimulation, State


class ProcessTests(unittest.TestCase):
    def advance_until(self, sim, state):
        for _ in range(1000):
            if sim.state == state:
                return
            sim.tick(0.05)
            self.assertFalse(
                sim.conveyor_motor and not sim.pusher_home
            )
        self.fail(f"Did not reach {state}; current state: {sim.state}")

    def prepare_piece(self):
        sim = ProcessSimulation()
        sim.start()
        piece_id = sim.load_piece("example.png")
        self.advance_until(sim, State.INSPECTING)
        return sim, piece_id

    def test_normal_piece_counted_once(self):
        sim, piece_id = self.prepare_piece()
        self.assertTrue(sim.submit_result(piece_id, 0.14, 0.61))
        self.advance_until(sim, State.IDLE)
        for _ in range(20):
            sim.tick(0.05)
        self.assertEqual((sim.accepted, sim.rejected), (1, 0))
        self.assertEqual(len(sim.history), 1)

    def test_rejected_piece_and_pause_during_retraction(self):
        sim, piece_id = self.prepare_piece()
        sim.submit_result(piece_id, 0.90, 0.61)
        self.advance_until(sim, State.RETRACTING)
        self.assertEqual(sim.rejected, 1)
        sim.stop()
        for _ in range(30):
            sim.tick(0.05)
        self.assertTrue(sim.pusher_home)
        sim.start()
        self.advance_until(sim, State.IDLE)
        self.assertEqual(sim.rejected, 1)
        self.assertEqual(len(sim.history), 1)

    def test_pause_preserves_piece_and_position(self):
        sim = ProcessSimulation()
        sim.start()
        piece_id = sim.load_piece("example.png")
        sim.tick(0.2)
        position = sim.piece.position
        sim.stop()
        sim.tick(2.0)
        self.assertEqual(sim.piece.position, position)
        self.assertEqual(sim.piece.piece_id, piece_id)
        self.assertFalse(sim.conveyor_motor)
        sim.start()
        self.advance_until(sim, State.INSPECTING)

    def test_emergency_requires_removal_reset_and_start(self):
        sim, _ = self.prepare_piece()
        sim.set_emergency_stop(True)
        sim.set_emergency_stop(False)
        self.assertEqual(sim.state, State.FAULT)
        self.assertFalse(sim.running)
        with self.assertRaises(ValueError):
            sim.reset()
        sim.remove_faulted_piece()
        sim.reset()
        self.assertEqual(sim.aborted, 1)
        self.assertEqual(sim.state, State.IDLE)
        self.assertFalse(sim.running)
        self.assertEqual(sim.history[0]["outcome"], "aborted")

    def test_wrong_piece_id_causes_fault(self):
        sim, piece_id = self.prepare_piece()
        self.assertFalse(sim.submit_result(piece_id + 1, 0.10, 0.61))
        self.assertEqual(sim.state, State.FAULT)
        self.assertEqual(sim.accepted, 0)

    def test_inference_timeout(self):
        sim, _ = self.prepare_piece()
        sim.tick(sim.inference_timeout)
        self.assertEqual(sim.state, State.FAULT)
        self.assertEqual(sim.accepted, 0)

    def test_conveyor_jam_timeout_and_recovery(self):
        sim = ProcessSimulation(movement_timeout=1.0)
        sim.start()
        sim.load_piece("example.png")
        sim.tick(0.1)

        sim.conveyor_jammed = True
        position = sim.piece.position
        sim.tick(0.2)

        self.assertEqual(sim.piece.position, position)
        self.assertTrue(sim.conveyor_motor)

        sim.tick(0.8)
        self.assertEqual(sim.state, State.FAULT)
        self.assertFalse(sim.conveyor_motor)
        self.assertEqual(sim.alarm, "Movement timeout.")
        self.assertEqual((sim.accepted, sim.rejected), (0, 0))

        sim.remove_faulted_piece()
        with self.assertRaises(ValueError):
            sim.reset()

        sim.conveyor_jammed = False
        sim.reset()
        self.assertEqual(sim.state, State.IDLE)
        self.assertFalse(sim.running)
        self.assertEqual(sim.aborted, 1)

    def test_conveyor_jam_blocks_start(self):
        sim = ProcessSimulation()
        sim.conveyor_jammed = True
        with self.assertRaises(ValueError):
            sim.start()
        self.assertFalse(sim.running)
        
    def test_pusher_conflict_blocks_motion_and_recovery(self):
        sim = ProcessSimulation()
        sim.start()
        sim.load_piece("example.png")
        sim.tick(0.1)
        position = sim.piece.position

        sim.set_pusher_sensor_conflict(True)

        self.assertTrue(sim.pusher_home)
        self.assertTrue(sim.pusher_extended)
        self.assertEqual(sim.state, State.FAULT)
        self.assertFalse(sim.conveyor_motor)
        self.assertFalse(sim.reject_pusher)

        sim.tick(0.2)
        self.assertEqual(sim.piece.position, position)
        self.assertEqual((sim.accepted, sim.rejected), (0, 0))

        for action in (sim.start, sim.reset, sim.remove_faulted_piece):
            with self.assertRaises(ValueError):
                action()

        sim.set_pusher_sensor_conflict(False)
        self.assertEqual(sim.state, State.FAULT)
        self.assertFalse(sim.running)

        sim.remove_faulted_piece()
        sim.reset()
        self.assertEqual(sim.state, State.IDLE)
        self.assertFalse(sim.running)
        self.assertEqual(sim.aborted, 1)

    def test_pusher_conflict_during_extension_does_not_count_rejection(self):
        sim, piece_id = self.prepare_piece()
        sim.submit_result(piece_id, 0.9, 0.61)
        self.advance_until(sim, State.EXTENDING)
        sim.tick(0.2)
        self.assertFalse(sim.pusher_home)

        sim.set_pusher_sensor_conflict(True)
        sim.tick(0.05)
        self.assertEqual(sim.rejected, 0)
        self.assertEqual(sim.state, State.FAULT)

        sim.set_pusher_sensor_conflict(False)
        with self.assertRaises(ValueError):
            sim.remove_faulted_piece()

        for _ in range(30):
            sim.tick(0.05)

        self.assertTrue(sim.pusher_home)
        sim.remove_faulted_piece()
        sim.reset()
        self.assertEqual(sim.aborted, 1)
        self.assertEqual(sim.rejected, 0)

if __name__ == "__main__":
    unittest.main()