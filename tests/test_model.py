import math
import unittest

from bucklab import BuckInputs, analyze


class BuckModelTests(unittest.TestCase):
    def solve(self, resistance):
        return analyze(BuckInputs(24, 0.5, 50e-6, 100e-6, 100000, resistance))

    def test_ccm_hand_calculation(self):
        result = self.solve(10)
        self.assertEqual(result.mode, "CCM")
        self.assertAlmostEqual(result.critical_load_ohm, 20)
        self.assertAlmostEqual(result.critical_inductance_h, 25e-6)
        self.assertAlmostEqual(result.conduction_parameter, 1)
        self.assertAlmostEqual(result.output_voltage_v, 12)
        self.assertAlmostEqual(result.output_current_a, 1.2)
        self.assertAlmostEqual(result.inductor_current_min_a, 0.6)
        self.assertAlmostEqual(result.inductor_current_peak_a, 1.8)
        self.assertAlmostEqual(result.inductor_ripple_pp_a, 1.2)
        self.assertAlmostEqual(result.capacitor_ripple_pp_v, 0.015)
        self.assertAlmostEqual(result.diode_fraction, 0.5)
        self.assertEqual(result.idle_fraction, 0)

    def test_threshold_touches_zero_without_idle_duration(self):
        result = self.solve(20)
        self.assertEqual(result.mode, "BOUNDARY")
        self.assertEqual(result.inductor_current_min_a, 0)
        self.assertEqual(result.inductor_current_at(0), 0)
        self.assertEqual(result.inductor_current_at(1), 0)
        self.assertAlmostEqual(result.inductor_current_at(0.5), 1.2)
        self.assertAlmostEqual(result.capacitor_ripple_pp_v, 0.015)
        self.assertEqual(result.idle_fraction, 0)

    def test_dcm_against_independent_closed_form(self):
        result = self.solve(40)
        gain = (math.sqrt(5.0) - 1.0) / 2.0
        self.assertEqual(result.mode, "DCM")
        self.assertAlmostEqual(result.output_voltage_v, 24 * gain)
        self.assertAlmostEqual(result.diode_fraction, 0.5 * (1 - gain) / gain)
        self.assertAlmostEqual(result.inductor_current_peak_a, (24 - 24 * gain) * 0.5 / 5)
        self.assertEqual(result.inductor_current_min_a, 0)
        self.assertEqual(result.inductor_current_at(0.9), 0)
        self.assertGreater(result.idle_fraction, 0)
        # Simplified exact positive-charge result for this specific load and duty.
        expected_ripple = (51 * math.sqrt(5.0) - 93) / 1600
        self.assertAlmostEqual(result.capacitor_ripple_pp_v, expected_ripple, places=14)

    def test_both_sides_converge_to_continuous_boundary(self):
        boundary = self.solve(20)
        for resistance, expected_mode in [(20 * (1 - 1e-7), "CCM"), (20 * (1 + 1e-7), "DCM")]:
            with self.subTest(resistance=resistance):
                near = self.solve(resistance)
                self.assertEqual(near.mode, expected_mode)
                self.assertAlmostEqual(near.output_voltage_v, boundary.output_voltage_v, places=5)
                self.assertAlmostEqual(near.capacitor_ripple_pp_v, boundary.capacitor_ripple_pp_v, places=7)

    def test_numerical_current_balance_and_charge_ripple(self):
        # Independently integrate the sampled waveform over a cycle, including zero current in DCM.
        n = 8192
        for resistance in (7, 20, 45):
            with self.subTest(resistance=resistance):
                result = self.solve(resistance)
                dt = 1 / (n * result.inputs.fs_hz)
                previous = result.inductor_current_at(0)
                i_integral = 0.0
                v = 0.0
                v_min = v_max = 0.0
                for k in range(1, n + 1):
                    current = result.inductor_current_at(k / n)
                    i_mid = (previous + current) / 2
                    i_integral += i_mid * dt
                    v += (i_mid - result.output_current_a) * dt / result.inputs.c_f
                    v_min = min(v_min, v)
                    v_max = max(v_max, v)
                    previous = current
                self.assertAlmostEqual(i_integral / (n * dt), result.output_current_a, places=7)
                self.assertAlmostEqual(v, 0, places=7)
                self.assertAlmostEqual(v_max - v_min, result.capacitor_ripple_pp_v, places=7)

    def test_mode_invariants_over_several_duties_and_loads(self):
        for duty in (0.08, 0.23, 0.47, 0.73, 0.92):
            critical_r = 10 / (1 - duty)
            for factor, mode in ((0.1, "CCM"), (0.99999, "CCM"), (1, "BOUNDARY"),
                                 (1.00001, "DCM"), (4, "DCM"), (300, "DCM")):
                with self.subTest(duty=duty, factor=factor):
                    result = analyze(BuckInputs(24, duty, 50e-6, 100e-6, 100e3, critical_r * factor))
                    self.assertEqual(result.mode, mode)
                    self.assertGreaterEqual(result.inductor_current_min_a, 0)
                    self.assertLessEqual(result.voltage_gain, 1)
                    self.assertGreaterEqual(result.voltage_gain, duty)
                    self.assertAlmostEqual(duty + result.diode_fraction + result.idle_fraction, 1)
                    self.assertAlmostEqual(
                        duty * (24 - result.output_voltage_v),
                        result.diode_fraction * result.output_voltage_v,
                    )
                    on_off_area = (
                        result.inductor_current_min_a + result.inductor_current_peak_a
                    ) * (duty + result.diode_fraction) / 2
                    self.assertAlmostEqual(on_off_area, result.output_current_a)

    def test_invalid_inputs_and_unrepresentable_values(self):
        good = dict(vin_v=24, duty=0.5, l_h=50e-6, c_f=100e-6, fs_hz=100000, r_ohm=40)
        for key, value in [("vin_v", False), ("vin_v", math.inf), ("duty", 0), ("duty", 1),
                           ("duty", math.nan), ("l_h", -1), ("c_f", 0), ("fs_hz", 0), ("r_ohm", -1)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                BuckInputs(**{**good, key: value})
        with self.assertRaisesRegex(ValueError, "numeric range"):
            analyze(BuckInputs(**{**good, "l_h": 1e307}))
        for phase in (-0.1, 1.1, math.nan):
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                self.solve(40).inductor_current_at(phase)

    def test_large_ripple_warning_is_an_explicit_flag(self):
        result = analyze(BuckInputs(24, 0.5, 50e-6, 1e-6, 100000, 10))
        self.assertGreater(result.ripple_ratio, 0.05)
        self.assertTrue(result.small_ripple_caution)
        self.assertFalse(self.solve(10).small_ripple_caution)


if __name__ == "__main__":
    unittest.main()
