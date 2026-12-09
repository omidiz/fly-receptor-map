"""Neuron IDs used by Shiu et al. (2024), with provenance.

v630 IDs come from figures.ipynb / example.ipynb of github.com/philshiu/Drosophila_brain_model (commit 91bdd1e).
Note: that code calls the GRN side "right" and this MN9 "left"; the FlyWire annotations (flywire_annotations
commit a83b277) give the opposite sides (GRNs left, MN9 right), which is consistent with a mirrored side convention.
Either way, MN9_CONTRA is contralateral to the stimulated sugar GRNs.
"""

# 21 labellar sugar GRNs stimulated in the paper (Fig. 1), v630 root IDs.
SUGAR_GRNS_630 = [
    720575940624963786, 720575940630233916, 720575940637568838, 720575940638202345, 720575940617000768,
    720575940630797113, 720575940632889389, 720575940621754367, 720575940621502051, 720575940640649691,
    720575940639332736, 720575940616885538, 720575940639198653, 720575940620900446, 720575940617937543,
    720575940632425919, 720575940633143833, 720575940612670570, 720575940628853239, 720575940629176663,
    720575940611875570,
]

MN9 = {
    # contralateral / ipsilateral to the stimulated GRNs
    "630": {"contra": 720575940660219265, "ipsi": 720575940645521262},
    # v783: the contra ID is unchanged. The ipsi v630 ID no longer exists; its v783 counterpart is the other
    # neuron annotated cell_type CB0701 (ingestion_motor_neuron, PhN) in flywire_annotations a83b277.
    "783": {"contra": 720575940660219265, "ipsi": 720575940618238523},
}

# Reference output shipped with the repository (authors' run of example.ipynb: v630, SUGAR_GRNS_630, 100 Hz, 30 trials).
REFERENCE_100HZ = "results/example/sugarR_100Hz.parquet"
