"""Initial layout from GD_DanceSettings. New assets follow these baseline dances."""

BASE_NAMES = (
    "TP_Unarmed_Dance_Twerk",
    "3P_Unarmed_Dance_Robot",
    "TP_Unarmed_Dance_SpongebobShuffle",
    "TP_Unarmed_Dance_TheWave",
    "3P_Unarmed_Dance_Batman",
    "3P_Unarmed_Dance_WiggleWiggle",
    "3P_Unarmed_Dance_Ballet",
    "3P_Unarmed_Dance_DiscoDad",
    "TP_Unarmed_Dance_A",
    "TP_Unarmed_Dance_C",
    "TP_Unarmed_Dance_D",
    "TP_Unarmed_Dance_E",
    "TP_Unarmed_Dance_F",
    "TP_Unarmed_Dance_G",
    "TP_Unarmed_Dance_H",
    "TP_Unarmed_Dance_I",
    "TP_Unarmed_Dance_J",
    "3P_Unarmed_Dance_L",
    "3P_Unarmed_Dance_M",
    "3P_Unarmed_Dance_Twist",
    "3P_Unarmed_Dance_SchoolBoy",
    "3P_Unarmed_Dance_Toby",
    "TP_Unarmed_Dance_HipMoves",
    "TP_Unarmed_Dance_EriksDance",
)

BASE_PATHS = tuple("/Game/CharacterStructure/Gear_Unarmed/TP/{0}.{0}".format(name) for name in BASE_NAMES)
