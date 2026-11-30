"""Implementations of the navigation Behaviour Annex computation contracts."""

import math


class NavigationSubprograms:
    def __init__(self, types, config):
        self.types = types
        self.config = config

    @staticmethod
    def append_scan(scan_value, history):
        return [*history, scan_value]

    def load_analysis_configuration(self):
        # A neutral mask is used when no robot-specific mask has been supplied.
        return (
            [], self.config["slidingWindowSize"], self.config["occlusionThreshold"],
            self.config["occlusionSensitivity"], self.config["replanningSensitivity"],
            self.config["behindRobotMask"],
        )

    def append_probability_sample(self, scan_value, window):
        if not scan_value.ranges or not math.isfinite(scan_value.angleIncrement) or scan_value.angleIncrement <= 0:
            raise ValueError("A navigation scan requires ranges and a positive finite angle increment.")
        probability = self.types.ProbLidarMask(
            [float(not math.isfinite(value) or value < 0 or value > self.config["maxScanRange"])
             for value in scan_value.ranges],
            scan_value.angleIncrement,
        )
        updated = [*window, probability]
        return updated, len(updated)

    def calculate_full_window_mask(self, window):
        # The RoboChart full-window branch computes head - last and removes last.
        first, last = window[0], window[-1]
        self._same_geometry(first, last)
        mask = self.types.ProbLidarMask(
            [(a - b) / len(window) for a, b in zip(first.values, last.values, strict=True)], first.baseAngle,
        )
        return window[:-1], mask

    def calculate_partial_window_mask(self, window):
        first = window[0]
        for mask in window[1:]:
            self._same_geometry(first, mask)
        return self.types.ProbLidarMask(
            [sum(values) / len(window) for values in zip(*(mask.values for mask in window), strict=True)],
            first.baseAngle,
        )

    @staticmethod
    def _same_geometry(first, second):
        if len(first.values) != len(second.values) or not math.isclose(first.baseAngle, second.baseAngle):
            raise ValueError("Navigation masks must have the same length and angular resolution.")

    @staticmethod
    def _shift(values, steps):
        if not values:
            return []
        offset = steps % len(values)
        return values[-offset:] + values[:-offset] if offset else list(values)

    @classmethod
    def _combine_rotations(cls, values, steps, combine):
        # Further rotations repeat once each index has been visited.
        count = min(abs(steps), max(len(values) - 1, 0))
        direction = 1 if steps >= 0 else -1
        result = list(values)
        for step in range(1, count + 1):
            rotated = cls._shift(values, direction * step)
            result = [combine(a, b) for a, b in zip(result, rotated, strict=True)]
        return result

    def filter_probability_mask(self, probability_mask, threshold, sensitivity, behind_robot_mask):
        values = [value > threshold for value in probability_mask.values]
        for combine in (lambda a, b: a or b, lambda a, b: a and b):
            for angle in (sensitivity, -sensitivity):
                steps = math.floor(angle / probability_mask.baseAngle + 0.5)
                values = self._combine_rotations(values, steps, combine)
        if behind_robot_mask:
            values = [a or b for a, b in zip(values, behind_robot_mask, strict=True)]
        return self.types.BoolLidarMask(values, probability_mask.baseAngle)

    @staticmethod
    def append_lidar_mask(lidar_mask, history):
        return [*history, lidar_mask]

    def detect_anomaly(self, lidar_mask, planned_mask, replanning_sensitivity, awaiting_adaptation):
        if awaiting_adaptation:
            return False
        if planned_mask is None:
            distance = sum(lidar_mask.values)
        else:
            self._same_geometry(lidar_mask, planned_mask)
            distance = sum(a != b for a, b in zip(lidar_mask.values, planned_mask.values, strict=True))
        return distance > replanning_sensitivity

    def load_planning_configuration(self):
        return self.config["PI"]

    @staticmethod
    def measure_rotation(mask, pi_value):
        if not mask.values or not math.isfinite(mask.baseAngle) or mask.baseAngle <= 0:
            raise ValueError("Cannot measure rotations from an empty mask or invalid angular resolution.")
        # Positive sweep starts at zero, negative sweep starts at -PI.
        positive_count = min(math.ceil(pi_value / mask.baseAngle), len(mask.values))
        positive, negative = mask.values[:positive_count], mask.values[positive_count:]
        maximum = max((i * mask.baseAngle for i, blocked in enumerate(positive) if blocked), default=0.0)
        minimum = min((-pi_value + i * mask.baseAngle for i, blocked in enumerate(negative) if blocked), default=0.0)
        return minimum, maximum

    def _directions(self, *commands):
        return self.types.SpinConfig([self.types.Direction(*command) for command in commands], 8)

    def make_directions(self, min_rotation, max_rotation, pi_value):
        if min_rotation == max_rotation:
            return self._directions()
        if min_rotation >= 0:
            return self._directions((1, max_rotation), (-1, max_rotation))
        if max_rotation <= 0:
            return self._directions((-1, -min_rotation), (1, -min_rotation))
        difference = max_rotation - min_rotation
        if difference > pi_value:
            return self.make_full_spin(pi_value)
        if -min_rotation <= max_rotation:
            return self._directions((1, max_rotation), (-1, difference), (1, -min_rotation))
        return self._directions((-1, -min_rotation), (1, difference), (-1, max_rotation))

    def make_full_spin(self, pi_value):
        return self._directions((1, 2 * pi_value))

    @staticmethod
    def prepare_verification(masks, directions_value):
        if not masks:
            raise ValueError("Verification requires at least one lidar mask.")
        return masks[-1], len(directions_value.commands)

    def combine_rotation(self, directions_value, rotation_index, combined_mask):
        command = directions_value.commands[rotation_index - 1]
        steps = math.floor(command.omega * command.duration / combined_mask.baseAngle + 0.5)
        values = self._combine_rotations(combined_mask.values, steps, lambda a, b: a and b)
        return self.types.BoolLidarMask(values, combined_mask.baseAngle)

    @staticmethod
    def evaluate_mask(combined_mask):
        return not any(combined_mask.values)
