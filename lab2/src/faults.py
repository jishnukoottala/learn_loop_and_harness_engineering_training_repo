from dataclasses import dataclass


@dataclass
class Faults:
    f1_timeout: bool = False
    f2_bad_args: bool = False
    f3_oversize: bool = False
    f4_dup: bool = False
    leak_clock: bool = False
