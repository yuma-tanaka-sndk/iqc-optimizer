import os
import json

WORKSPACE_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

DEFAULT_DS_FILE = os.path.join(WORKSPACE_ROOT, "DS BBK chip all 260515 rev4.csv")
DEFAULT_CDSEM_FILE = os.path.join(WORKSPACE_ROOT, "07. ST 3SEM CD1CD2 chip.csv")
OUTPUT_DIR = os.path.join(WORKSPACE_ROOT, "output", "iqc-optimizer")

PASS_BINS = {200, 180, 199}

DEFAULT_BIN_MAP = {
    200: "Pass", 180: "Pass", 199: "Pass",
    # Leakage (BL leak, CBL leak)
    3: "Leakage", 4: "Leakage", 6: "Leakage", 7: "Leakage",
    8: "Leakage", 50: "Leakage", 51: "Leakage",
    # OpenFail
    10: "OpenFail", 11: "OpenFail", 13: "OpenFail", 12: "OpenFail",
    15: "OpenFail",
    # RetentionFail
    21: "RetentionFail", 22: "RetentionFail", 23: "RetentionFail",
    24: "RetentionFail", 25: "RetentionFail",
    # ShortFail
    16: "ShortFail", 17: "ShortFail", 18: "ShortFail",
    # PGM_Fail (program)
    26: "PGM_Fail", 27: "PGM_Fail", 29: "PGM_Fail",
    # ERS_Fail (erase)
    33: "ERS_Fail", 34: "ERS_Fail", 35: "ERS_Fail", 36: "ERS_Fail",
    # InterfaceFail
    58: "InterfaceFail", 59: "InterfaceFail",
    # IDDQ
    64: "IDDQ", 65: "IDDQ", 66: "IDDQ", 67: "IDDQ", 68: "IDDQ",
    69: "IDDQ", 70: "IDDQ", 71: "IDDQ", 72: "IDDQ", 73: "IDDQ",
    74: "IDDQ", 75: "IDDQ", 76: "IDDQ", 77: "IDDQ", 78: "IDDQ",
    79: "IDDQ", 80: "IDDQ", 81: "IDDQ", 82: "IDDQ", 83: "IDDQ",
    84: "IDDQ", 85: "IDDQ", 87: "IDDQ", 88: "IDDQ",
    # Bit-level failures
    100: "BitFail", 101: "BitFail", 104: "BitFail", 105: "BitFail",
    108: "BitFail", 109: "BitFail", 110: "BitFail", 111: "BitFail",
    112: "BitFail", 113: "BitFail", 118: "BitFail", 121: "BitFail",
    # Multi-block / cluster failures
    133: "ClusterFail", 135: "ClusterFail", 137: "ClusterFail",
    139: "ClusterFail", 143: "ClusterFail", 144: "ClusterFail",
    145: "ClusterFail", 146: "ClusterFail", 147: "ClusterFail",
    148: "ClusterFail", 149: "ClusterFail", 150: "ClusterFail",
    # Semi-pass / marginal
    159: "Marginal", 160: "Marginal", 161: "Marginal",
    169: "Marginal", 170: "Marginal", 171: "Marginal",
    172: "Marginal", 173: "Marginal", 181: "Marginal",
    182: "Marginal", 183: "Marginal", 184: "Marginal",
}

FAILURE_CATEGORIES = [
    "Leakage", "OpenFail", "RetentionFail", "ShortFail",
    "PGM_Fail", "ERS_Fail", "InterfaceFail", "IDDQ",
    "BitFail", "ClusterFail", "Marginal",
]

DEFAULT_WEIGHTS = {"failure_rate": 0.40, "coverage": 0.35, "diversity": 0.25}
DEFAULT_MIN_FAILURE_RATE = 0.10
DEFAULT_NUM_POSITIONS = 10


def load_bin_map(path=None):
    bin_map = dict(DEFAULT_BIN_MAP)
    if path and os.path.exists(path):
        with open(path) as f:
            user_map = json.load(f)
        for k, v in user_map.items():
            bin_map[int(k)] = v
    return bin_map


def get_category(bin_code, bin_map):
    if bin_code in bin_map:
        return bin_map[bin_code]
    return "Other"
