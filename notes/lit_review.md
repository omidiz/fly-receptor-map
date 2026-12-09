# Literature review — Phase 1 novelty check (2026-12-09)

## How sources were verified

A paper is listed here only if its DOI was resolved (Crossref record) and its abstract read (PubMed,
bioRxiv API or OpenAlex). Where a statement comes from the **full text**, this is marked *(full text, PMC)*;
the full text was read via PubMed Central. Statements without that mark come from the abstract only.
Preprints are marked **[unreviewed preprint]**. The machine-readable list is in `notes/lit_verified.jsonl`.
bioRxiv/medRxiv web pages returned HTTP 403 from the dev container; the bioRxiv API worked.

Search coverage: OpenAlex queries (2018–2026), PubMed/PMC, and web search, on 2026-12-09. A novelty check
can show that something *was not found*. It cannot prove that it does not exist. Re-run the searches before
submission.

---

## Verdict

| Question | What exists | What is open |
|---|---|---|
| **(a)** Receptor maps on FlyWire/hemibrain cell types | Receptor/peptide maps for **single subsystems** on FlyWire: clock neurons, neurosecretory cells, IPCs, central complex, optic lobe. **Anatomical** (not cell-type-resolved) brain-wide receptor expression from knock-in GAL4 libraries. | **No brain-wide map** of DA / 5-HT / OA / feeding-peptide receptors assigned to FlyWire cell types was found. **Open**, with risk: the 2026 central-brain atlas (Allen et al.) makes such a map feasible, so others may do it soon. |
| **(b)** Matching scRNA-seq clusters to connectome cell types | Methods: marker/label transfer, correlation with bulk RNA-seq of genetically labelled types, genetic intersection, cell counts + Hox codes. Solid type-level matching in the **optic lobe**, for Kenyon cells, clock neurons, neurosecretory cells and GRNs. **Hemilineage-level** matching for the central brain and VNC. | **No published table** of Fly Cell Atlas clusters to FlyWire cell types was found. For most central-brain types, type-level matching is **not realistic** with current data (see the (b) section below). |
| **(c)** Connectome models with internal state | Shiu et al. 2024 LIF model (states that internal state is not modelled); whole-brain models of spontaneous activity, feeding-vs-escape and takeoff; a central-complex sleep model. | **No whole-brain connectome model** was found that implements hunger or satiety through **receptor-informed** gain/threshold changes and tests it against experimental hunger effects. **Open.** |
| **(d)** Hunger effects on taste and feeding | Well established: sugar GRN sensitization (dopamine via DopEcR, dNPF upstream), bitter GRN desensitization (sNPF→sNPFR in GABAergic neurons, AKHR, reduced OA-VL octopamine/tyramine). Central hunger nodes G2N-1 and Clavicle (but not MN9 or other pathway neurons). sGPNs and IN1 are more responsive in hungry flies. ISN/AKH sugar–water balance. | Mechanisms are known piecemeal. Whether receptor distributions **predict** where hunger acts in the whole network has not been tested. |

**Overall:** the combination (brain-wide receptor map on FlyWire → state-dependent modulation of the whole-brain LIF
model → test against known hunger effects with null models) appears **novel**. The weakest link is (b): the matching
can be done at cell-type level only for a minority of types. **Recommendation:** use the Allen et al. 2026
central-brain atlas as the main transcriptomic source, with the Fly Cell Atlas head data as a secondary source.
Work at two resolutions: cell type where it is validated, hemilineage elsewhere. This is a change to the original
plan and needs the user's decision (see `notes/decisions.md`).

---

## (a) Receptor / neuropeptide expression mapped onto connectome cell types

- **Reinhard … Zandawala (2024).** Synaptic connectome of the *Drosophila* circadian clock. *Nat Commun.*
  https://doi.org/10.1038/s41467-024-54694-0 — FlyWire connectome of ~240 clock neurons. It combines single-cell
  transcriptomics with receptor mapping to infer paracrine peptidergic signalling. **Clock subsystem only.**
- **McKim … Zandawala (2026).** Synaptic connectome of a neurosecretory network in the *Drosophila* brain.
  *eLife.* https://doi.org/10.7554/elife.102684.3 — FlyWire connectome of the neurosecretory cells (NSCs). Most NSCs
  have dendrites in the SEZ, but gustatory input to them is largely indirect. Enteric neurons are the strongest
  influencers of NSC activity. **NSCs only.**
- **Held … Ache (2025).** Aminergic and peptidergic modulation of insulin-producing cells in *Drosophila*.
  *eLife.* https://doi.org/10.7554/elife.99548.3 — snRNA-seq, receptor expression mapping and connectomics of IPCs.
  IPCs express heterogeneous receptor profiles, and some modulatory inputs excite one subset of IPCs and inhibit
  another. **IPCs only.** Also a warning for us: receptor heterogeneity *within* a cell type.
- **Wolff … Rubin (2025).** Cell type-specific driver lines targeting the *Drosophila* central complex and
  their use to investigate neuropeptide expression and sleep regulation. *eLife.* https://doi.org/10.7554/elife.104764.3
  — FISH survey of neuropeptides and receptors in the central brain. "Neuropeptide receptors were expressed more broadly
  and at lower levels." 51 of 85 central-complex cell types express at least one neuropeptide. **Central complex.**
- **Davis … Henry (2020).** A genetic, genomic, and computational resource for exploring neural circuit
  function. *eLife.* https://doi.org/10.7554/elife.50901 — TAPIN-seq transcriptomes for 100 driver lines covering
  **67 visual-system cell types**, combined with connectomes, including hypotheses based on receptor expression.
  **Optic lobe.**
- **Allen … Goodwin (2026).** A high-resolution atlas of the brain predicts lineage and birth order underlying
  neuronal identity. *Cell Genomics.* https://doi.org/10.1016/j.xgen.2025.101103 — includes neuropeptide and
  neuropeptide-receptor dot plots for annotated **type II lineage** cell types, e.g. AstA/AstA-R1 in hDeltaK
  *(full text, PMC)*. See (b).
- **Kondo … Tanimoto (2020).** Neurochemical organization of the *Drosophila* brain visualized by endogenously
  tagged neurotransmitter receptors. *Cell Rep.* https://doi.org/10.1016/j.celrep.2019.12.018 — T2A-GAL4 knock-ins
  for 75 neurotransmitter receptors, profiled across the brain. **Anatomical, not cell-type-assigned.** Possibly
  usable as independent validation data at neuropil level.
- **Deng … Rao (2019).** Chemoconnectomics: mapping chemical transmission in *Drosophila*. *Neuron.*
  https://doi.org/10.1016/j.neuron.2019.01.045 — knock-out and knock-in lines for "chemoconnectome" genes
  (transmitters, peptides, receptors). Tool resource; no FlyWire assignment.
- **El-Kholy … Roeder (2015).** Expression analysis of octopamine and tyramine receptors in *Drosophila*.
  *Cell Tissue Res.* https://doi.org/10.1007/s00441-015-2137-4 — promoter-GAL4 expression for 7 OA/TA receptors.
  All are expressed in the mushroom bodies.
- **Fukuda … Yoshii (2025).** Neurotransmitter and receptor mapping in *Drosophila* circadian clock neurons via
  T2A-GAL4 screening. *J Biol Rhythms.* https://doi.org/10.1177/07487304251349887 — 22 receptor genes in clock
  neurons, including DA and 5-HT receptors in l-LNv. Possible **held-out validation** for clock cell types.
- **Schoofs … Pankratz (2024).** Serotonergic modulation of swallowing in a complete fly vagus nerve
  connectome. *Curr Biol.* https://doi.org/10.1016/j.cub.2024.08.025 — Piezo mechanosensory neurons → 6 serotonergic
  neurons → 5-HT7-expressing swallowing motor neurons. Larval EM volume.
- **Eckstein … Funke (2024).** Neurotransmitter classification from electron microscopy images at synaptic sites
  in *Drosophila melanogaster*. *Cell.* https://doi.org/10.1016/j.cell.2024.03.016 — transmitter predictions for
  6 transmitters, including DA, 5-HT and OA (94% neuron-level accuracy). These give the **sender** side of
  neuromodulation in FlyWire (`top_nt`). The receptor side is what we add.
- Method precedent in another species: **Ripoll-Sánchez … Schafer (2023).** The neuropeptidergic connectome of
  *C. elegans*. *Neuron.* https://doi.org/10.1016/j.neuron.2023.09.043 — draft peptide–receptor signalling network
  from expression + ligand–receptor biochemistry. Our map is the analogous step for monoamine and feeding-peptide
  receptors on the fly connectome.

## (b) Matching transcriptomic clusters to connectome cell types

### Sources

- **Li … Zinzen (2022).** Fly Cell Atlas: a single-nucleus transcriptomic atlas of the adult fruit fly.
  *Science.* https://doi.org/10.1126/science.abk2432 — 580,000 nuclei. *(full text, PMC)*: "In the head, we annotated
  81 mostly neuronal cell types". "A big clump of neurons remained unannotated …, indicating that our dataset cannot
  resolve the complexity of the central brain". Resolved head types include optic lobe types (e.g. T4/T5 subtypes,
  Mi1, Mi15), photoreceptor subtypes, Kenyon cells (α/β, α′/β′, γ), peptidergic (dimm, Pdf) and olfactory projection
  neuron subtypes.
- **Davie … Aerts (2018).** A single-cell transcriptome atlas of the aging *Drosophila* brain. *Cell.*
  https://doi.org/10.1016/j.cell.2018.05.057 — 87 initial clusters, then subclustered.
- **Allen … Goodwin (2026).** *Cell Genomics.* https://doi.org/10.1016/j.xgen.2025.101103 *(full text, PMC)*:
  329,466 central-brain neurons (~9.8× coverage of FlyWire central-brain neuron counts); 246 broad types and 4,167
  subtypes. "Central brain neurons from the Fly Cell Atlas (FCA) comprise only 3.8% of the neurons recovered in our
  dataset", and most FCA central-brain neurons "remained unresolvable and therefore unannotated".
  - Matching to FlyWire was done (i) by **cell counts** (atlas vs FlyWire, Fig. 1D) and (ii) by **genetic
    intersection**: in 8/8 cases a transcriptional type corresponded to a **hemilineage**.
  - Further routes: correlation with bulk RNA-seq of FACS-sorted, genetically labelled central-complex types
    (type II lineages); and cell numbers + Hox expression for Hugin neuroendocrine subtypes (4 cells per brain).
  - Data: GEO **GSE296540** (reachable from the dev container on 2026-12-09); browser at flycns.com.
- **Cachero … Donà (2026).** A global molecular code for birth order and neuronal identity in *Drosophila*.
  *Nature.* https://doi.org/10.1038/s41586-026-10797-w (preprint https://doi.org/10.1101/2025.07.16.664682)
  *(full text, PMC)*. This is a VNC developmental atlas at 38× coverage relative to the MANC connectome.
  - "A minimum of 20–30 cells is needed to identify a cell type in scRNA-seq datasets."
  - Outside the optic lobes, "most cell types are represented by around 2 neurons per hemisphere".
  - Low-coverage atlases "reported ten times fewer neuronal types".
  - Even at 38× coverage, hemilineage identity was assigned to >95% of secondary and 44% of primary neurons. Each
    hemilineage links to connectome groups of "on average, 153 neurons and 60 neuronal types". **The reliable unit is
    the hemilineage, not the cell type.**
- **Özel … Desplan (2020).** Neuronal diversity and convergence in a visual system developmental atlas.
  *Nature.* https://doi.org/10.1038/s41586-020-2879-3 — 275,000 optic lobe cells assigned to almost 200 cell types.
  Some subtypes with different connectivity converge to indistinguishable adult transcriptomes.
- **Yoo … Kurmangaliyev (2023).** Brain wiring determinants uncovered by integrating connectomes and
  transcriptomes. *Curr Biol.* https://doi.org/10.1016/j.cub.2023.08.020 — joint transcriptome–connectome analysis in
  the visual system.
- **Ma … Rosbash (2021).** A transcriptomic taxonomy of *Drosophila* circadian neurons around the clock. *eLife.*
  https://doi.org/10.7554/elife.63056 — at least 17 clock-neuron categories.
- **Janssens … Schnorrer (2025).** Spatial transcriptomics in the adult *Drosophila* brain and body. *eLife.*
  https://doi.org/10.7554/elife.92618.3 — 150-gene spatial panel used to place unannotated FCA clusters in the brain
  (proof of concept).
- **Tastekin … Ribeiro (2026).** The complete gustatory connectome of adult *Drosophila* … *Cell.*
  https://doi.org/10.1016/j.cell.2026.08.016 (preprint https://doi.org/10.1101/2025.08.25.671814) — GRN diversity with
  "molecular identity mapping". These annotations are now in `flywire_annotations` (commit message "incorporate
  Tastekin et al. (2026) annotations").
- Connectome cell typing: **Schlegel … Jefferis (2024).** Whole-brain annotation and multi-connectome cell
  typing of *Drosophila*. *Nature.* https://doi.org/10.1038/s41586-024-07686-5 — **8,453 cell types** in FlyWire.
  About one-third of hemibrain types could not be reliably re-identified. **Dorkenwald … Zandawala (2024).**
  Neuronal wiring diagram of an adult brain. *Nature.* https://doi.org/10.1038/s41586-024-07558-y.
  **Nern … Reiser (2025).** Connectome-driven neural inventory of a complete visual system. *Nature.*
  https://doi.org/10.1038/s41586-025-08746-0 — 732 optic lobe types.

### How many FlyWire cell types can realistically be matched? (assessment)

The tiers below are a judgement based on the sources above, not a measured result. The exact counts are a Phase 2
task.

| Tier | What | Resolution | Confidence | Basis |
|---|---|---|---|---|
| A | Optic lobe types; photoreceptors; Kenyon cells (3 classes); olfactory PN subtypes; clock neurons; neurosecretory classes; GRN classes | **cell type** (or small groups) | high | Özel 2020 (~200 types), Davis 2020 (67 types), FCA head annotations, Ma 2021, McKim 2026, Tastekin 2026 |
| B | Most central-brain neurons | **hemilineage** (groups of many FlyWire types) | medium–high | Allen 2026 (246 broad types ≈ hemilineages; 8/8 intersections), Cachero 2026 (VNC analogue) |
| C | Specific central types with genetic access or bulk RNA-seq (e.g. central complex, Hugin, monoaminergic subclusters) | **cell type** | medium | Allen 2026, Wolff 2025, Held 2025 |
| D | The remaining rare central-brain types (most of the 8,453; typically ~2 neurons per hemisphere), including many SEZ taste interneurons | none at type level | — | Cachero 2026 (≥20–30 cells per type needed) |

- **Fly Cell Atlas head alone:** at most the 81 annotated clusters, and fewer FlyWire cell types in practice.
  Several clusters are non-neuronal or sensory, and many FlyWire types have no counterpart. Almost all
  central-brain types are unresolved.
- **Consequence for Aim 1:** receptor expression must be estimated per hemilineage, with an uncertainty
  estimate, and refined to cell type only where tier A/C evidence exists. The receptor heterogeneity within a type
  (Held 2025, IPCs) argues for probabilistic rather than binary receptor assignment.

## (c) Connectome-based models with internal state

- **Shiu … Scott (2024).** A *Drosophila* computational brain model reveals sensorimotor processing. *Nature.*
  https://doi.org/10.1038/s41586-024-07763-9 (preprint https://doi.org/10.1101/2023.05.02.539144) — whole-brain LIF
  model; sugar/water GRN activation predicts feeding-initiation neurons. Its limitations include no internal state
  and no neuromodulation beyond excitation/inhibition. *(Caveat: this limitation was seen in a search snippet of the
  preprint full text, not read by us. Check it in the paper before citing it as a statement of the authors.)*
- **Lappalainen … Turaga (2024).** Connectome-constrained networks predict neural activity across the fly
  visual system. *Nature.* https://doi.org/10.1038/s41586-024-07939-3 — connectome + task-optimized parameters. No
  internal state. A model for "add parameters, then validate on held-out experiments".
- **Pospisil … Pillow (2024).** The fly connectome reveals a path to the effectome. *Nature.*
  https://doi.org/10.1038/s41586-024-07982-0 — linear dynamical model with the connectome as a prior.
- **Li … Wang (2026) [unreviewed preprint].** Connectome-constrained modeling identifies neurons and synapses that
  sustain spontaneous activity in *Drosophila*. https://doi.org/10.64898/2026.08.21.745055 — FlyWire whole-brain
  model fitted to spontaneous calcium activity. Resting state, not hunger.
- **XI … Chen (2025) [unreviewed preprint].** Whole-brain connectomics of *Drosophila* reveals a robust, distributed
  architecture for the suppression of feeding during escape. https://doi.org/10.64898/2025.12.14.694122 — FlyWire
  v783 simulation of escape vs feeding vs grooming. Behavioural conflict, but no neuromodulatory state.
- **Yıldırım (2026) [unreviewed preprint].** Some decisions are too deadly to learn.
  https://doi.org/10.64898/2026.11.27.769617 — uses a FlyWire LIF model for giant-fiber latency. A separate dynamic
  programme predicts hunger effects on takeoff. In the connectome model, "sugar input did not change" giant-fiber
  firing. Hunger is not modelled as neuromodulation.
- **Flores-Valle … Seelig (2021).** Integration of sleep homeostasis and navigation in *Drosophila*.
  *PLoS Comput Biol.* https://doi.org/10.1371/journal.pcbi.1009088 — sleep-pressure plasticity in a central-complex
  circuit model. Internal state, but a local circuit and not receptor-based.
- **Bates … Lee (2026).** Distributed control circuits across a brain-and-cord connectome. *Nature.*
  https://doi.org/10.1038/s41586-026-10735-w — brain + nerve cord connectome (BANC). A possible later substrate.
- Web searches also returned several hobby GitHub repositories that claim "hungry fly" simulations on FlyWire. They are
  not peer-reviewed, were not opened, and are not considered here.

## (d) Hunger effects on sugar/bitter taste and feeding

Effects are marked **[mechanism]** if the model would use them as an input (risk of circularity) or
**[test]** if they can serve as an independent prediction target.

- **Inagaki … Anderson (2012).** Visualizing neuromodulation in vivo: TANGO-mapping of dopamine signaling
  reveals appetite control of sugar sensing. *Cell.* https://doi.org/10.1016/j.cell.2011.12.022 — hunger enhances
  sugar sensitivity partly via dopamine release onto sugar GRNs, which increases sugar-evoked calcium influx.
  [mechanism]
- **Marella … Scott (2012).** Dopaminergic modulation of sucrose acceptance behavior in *Drosophila*. *Neuron.*
  https://doi.org/10.1016/j.neuron.2011.12.032 — dopamine modulates PER to sucrose but not to bitter or water. A single
  SEZ dopaminergic neuron triggers PER, and its activity depends on satiety state. [mechanism]
- **Inagaki … Anderson (2014).** Independent, reciprocal neuromodulatory control of sweet and bitter taste
  sensitivity during starvation in *Drosophila*. *Neuron.* https://doi.org/10.1016/j.neuron.2014.09.032 *(full text,
  PMC)*:
  - **Sugar ↑:** dopamine via DopEcR on Gr5a GRNs, with dNPF+ neurons genetically upstream.
  - **Bitter ↓:** requires sNPF from lateral neurosecretory cells, sNPFR in GABAergic neurons (not in bitter GRNs),
    and AKHR.
  - The bitter change is recruited at higher hunger levels than the sugar change.

  [mechanism; the ordering by hunger level = test]
- **LeDue … Gordon (2016).** Starvation-induced depotentiation of bitter taste in *Drosophila*. *Curr Biol.*
  https://doi.org/10.1016/j.cub.2016.08.028 — OA-VL octopaminergic/tyraminergic neurons near bitter GRN terminals.
  Octopamine and tyramine potentiate bitter GRNs, and starvation reduces OA-VL tonic firing. [mechanism]
- **Shiu … Scott (2022).** Taste quality and hunger interactions in a feeding sensorimotor circuit. *eLife.*
  https://doi.org/10.7554/elife.79887 *(full text, PMC)* — optogenetic activation in fed vs food-deprived flies:
  - Hunger increases PER when sugar GRNs, **G2N-1** or **Clavicle** are activated.
  - Hunger has no effect when **MN9** or the other pathway neurons are activated.
  - Bitter input inhibits the pathway at premotor neurons.

  **[test]**: a node-level pattern that a receptor-informed model should reproduce without being fitted to it.
- **Kain … Dahanukar (2015).** Secondary taste neurons that convey sweet taste and starvation in the *Drosophila*
  brain. *Neuron.* https://doi.org/10.1016/j.neuron.2015.01.005 — starvation increases the sucrose sensitivity of
  second-order sweet gustatory projection neurons (AMMC). **[test]**
- **Yapici … Vosshall (2016).** A taste circuit that regulates ingestion by integrating food and hunger
  signals. *Cell.* https://doi.org/10.1016/j.cell.2016.02.061 — IN1 interneurons (12 cholinergic): sucrose responses
  are larger and persistent in fasted flies, smaller in fed flies. **[test]**
- **Pool … Scott (2014).** Four GABAergic interneurons impose feeding restraint in *Drosophila*. *Neuron.*
  https://doi.org/10.1016/j.neuron.2014.05.006 — a central feeding threshold that is independent of nutritional state.
  Useful as a negative control: it should be *unchanged* by hunger.
- **Jourjine … Scott (2016).** Coupled sensing of hunger and thirst signals balances sugar and water
  consumption. *Cell.* https://doi.org/10.1016/j.cell.2016.06.046 — four ISNs are regulated by a nutrient hormone
  signal and by osmolality. **González Segarra … Scott (2023).** Hunger- and thirst-sensing neurons modulate a
  neuroendocrine network to coordinate sugar and water ingestion. *eLife.* https://doi.org/10.7554/elife.88143.3 —
  ISNs → BiT → IPCs, CCAP and CCHa2R-RA neurons, identified with the FlyWire connectome.
- **Mollá-Albaladejo … Sanchez-Alcaniz (2025).** Molecular characterization of gustatory second-order neurons
  reveals integrative mechanisms of gustatory and metabolic information. *eLife.* https://doi.org/10.7554/elife.100947.3
  — G2N bulk RNA-seq in fed vs starved flies. SELK (leucokinin) neurons receive sweet and bitter GRN input and
  starvation signals.
- **Zhao … Hartenstein (2022).** Identification of a GABAergic neuroblast lineage modulating sweet and bitter
  taste sensitivity. *Curr Biol.* https://doi.org/10.1016/j.cub.2022.10.029 — GABAergic TRdm lineage neurons respond to
  sweet and bitter; silencing them increases appetitive feeding.
- **Arntsen … Stanley (2026).** Insulin receptor signaling in gustatory cells suppresses sugar taste sensitivity
  and feeding in *Drosophila*. *iScience.* https://doi.org/10.1016/j.isci.2026.117524 — InR in sweet GRNs suppresses
  sucrose sensitivity. [mechanism; satiety side]
- **Senapati … Lin (2019).** A neural mechanism for deprivation state-specific expression of relevant memories
  in *Drosophila*. *Nat Neurosci.* https://doi.org/10.1038/s41593-019-0515-z — leucokinin neurons are active in
  hunger and thirst and act on mushroom-body DANs.
- **Zhang … Claridge-Chang (2026) [unreviewed preprint].** A mushroom-body output neuron that mediates
  octopamine-driven and hunger-motivated feeding in *Drosophila*. https://doi.org/10.64898/2026.03.13.711740 —
  OA VPM3/4 and DA PPL101 converge on MBON11.
- **Li … Gordon (2025).** Functional imaging and connectome analyses reveal organizing principles of taste circuits
  in *Drosophila*. *Curr Biol.* https://doi.org/10.1016/j.cub.2025.04.035 — most SEZ taste neurons encode a single
  modality (connectome + calcium imaging). Useful baseline (fed/unspecified state).
- Review: **Lin … Tsao (2019).** Neural basis of hunger-driven behaviour in *Drosophila*. *Open Biol.*
  https://doi.org/10.1098/rsob.180259.

### Candidate held-out tests for Aim 3 (to be decided in Phase 2)

Neurons whose modulation is *imposed* from literature mechanisms (GRN dopamine/DopEcR, sNPFR-GABA, OA-VL) cannot also
be used to validate the model. Candidate independent targets:

1. The **node pattern** of Shiu et al. 2022: hunger acts at GRNs, G2N-1 and Clavicle, and not at MN9 or the other
   pathway neurons.
2. Increased sucrose responses of sGPNs (Kain & Dahanukar 2015) and IN1 (Yapici et al. 2016) in hungry flies.
3. The **ordering by hunger level** (sugar change before bitter change; Inagaki et al. 2014) as a function of
   modulation strength.
4. **Negative control:** the four GABAergic restraint neurons (Pool et al. 2014) are state-independent.

## To verify (not yet opened; do not cite)

- Primary papers cited inside the sources above for the hunger-related roles of AKH, Hugin and NPF in adults.
- Wolff et al. bulk RNA-seq of FACS-sorted central-complex types, used by Allen et al. (their ref. 68): confirm which
  paper it is.
- The Shiu et al. 2024 limitations statement (see (c)).
