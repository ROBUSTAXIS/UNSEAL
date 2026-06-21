# Finite Element Analysis of Composite Pressure Vessels

## Abstract

This report presents the structural analysis of a Type IV composite overwrapped pressure vessel (COPV) designed for hydrogen storage at 700 bar. A finite element model was developed to predict stress distribution, burst pressure, and fatigue life under cyclic loading conditions.

---

## 1. Design Specifications

### 1.1 Vessel Geometry

The pressure vessel consists of a high-density polyethylene (HDPE) liner overwrapped with carbon fiber reinforced polymer (CFRP). The key dimensions are listed in Table 1.

| Parameter | Symbol | Value | Unit |
|:---|:---:|---:|:---|
| Inner diameter | Dᵢ | 350 | mm |
| Outer diameter | Dₒ | 412 | mm |
| Total wall thickness | t | 31 | mm |
| Liner thickness | tₗ | 5 | mm |
| CFRP thickness | t_c | 26 | mm |
| Cylinder length | L | 860 | mm |
| Internal volume | V | 82.7 | L |
| Design pressure | P_d | 700 | bar |
| Burst pressure (required) | P_b | 1575 | bar |

**Table 1.** Pressure vessel design parameters.

### 1.2 Material Properties

| Property | HDPE Liner | T700S/Epoxy (Long.) | T700S/Epoxy (Trans.) |
|:---|---:|---:|---:|
| Elastic modulus (GPa) | 1.1 | 135 | 8.5 |
| Poisson's ratio | 0.42 | 0.27 | 0.35 |
| Tensile strength (MPa) | 32 | 2550 | 42 |
| Density (kg/m³) | 950 | 1560 | 1560 |
| CTE (10⁻⁶/K) | 150 | -0.1 | 28 |

**Table 2.** Material properties used in the FE model.

### 1.3 Load Cases

The following load cases were analyzed:

1. **Autofrettage** — Internal pressure of 1050 bar (1.5 × P_d) applied once during manufacturing
2. **Operating cycle** — Pressure cycling between 20 bar and 700 bar at ambient temperature
3. **Burst test** — Monotonically increasing pressure until failure
4. **Thermal soak** — Temperature range from -40°C to +85°C at P_d

## 2. Finite Element Model

<svg width="500" height="300" viewBox="0 0 500 300" xmlns="http://www.w3.org/2000/svg">
  <!-- Vessel cross-section (axisymmetric) -->
  <path d="M 80 60 L 420 60 Q 460 60 460 100 L 460 200 Q 460 240 420 240 L 80 240 Q 40 240 40 200 L 40 100 Q 40 60 80 60 Z" fill="none" stroke="#333" stroke-width="2"/>
  <path d="M 80 60 L 420 60 Q 460 60 460 100 L 460 200 Q 460 240 420 240 L 80 240 Q 40 240 40 200 L 40 100 Q 40 60 80 60 Z" fill="#1a5276" fill-opacity="0.3" stroke="none"/>
  <path d="M 100 80 L 400 80 Q 430 80 430 110 L 430 190 Q 430 220 400 220 L 100 220 Q 70 220 70 190 L 70 110 Q 70 80 100 80 Z" fill="#f5cba7" fill-opacity="0.6" stroke="#e67e22" stroke-width="1"/>
  <path d="M 110 90 L 390 90 Q 420 90 420 120 L 420 180 Q 420 210 390 210 L 110 210 Q 80 210 80 180 L 80 120 Q 80 90 110 90 Z" fill="#eaf2f8" stroke="none"/>
  <!-- Mesh lines -->
  <line x1="40" y1="100" x2="460" y2="100" stroke="#888" stroke-width="0.3"/>
  <line x1="40" y1="140" x2="460" y2="140" stroke="#888" stroke-width="0.3"/>
  <line x1="40" y1="180" x2="460" y2="180" stroke="#888" stroke-width="0.3"/>
  <line x1="40" y1="220" x2="460" y2="220" stroke="#888" stroke-width="0.3"/>
  <line x1="120" y1="60" x2="120" y2="240" stroke="#888" stroke-width="0.3"/>
  <line x1="200" y1="60" x2="200" y2="240" stroke="#888" stroke-width="0.3"/>
  <line x1="280" y1="60" x2="280" y2="240" stroke="#888" stroke-width="0.3"/>
  <line x1="360" y1="60" x2="360" y2="240" stroke="#888" stroke-width="0.3"/>
  <!-- Boss region -->
  <rect x="40" y="120" width="40" height="60" fill="none" stroke="#c0392b" stroke-width="1.5" stroke-dasharray="4,2"/>
  <text x="60" y="115" font-size="8" text-anchor="middle" fill="#c0392b">Refined</text>
  <!-- Boundary conditions -->
  <line x1="250" y1="240" x2="250" y2="280" stroke="#000" stroke-width="1"/>
  <polygon points="240,280 250,270 260,280" fill="#000"/>
  <line x1="230" y1="283" x2="270" y2="283" stroke="#000" stroke-width="1.5"/>
  <!-- Pressure arrows -->
  <line x1="250" y1="150" x2="250" y2="100" stroke="#e74c3c" stroke-width="1.5" marker-end="url(#arrowRed)"/>
  <line x1="250" y1="150" x2="250" y2="200" stroke="#e74c3c" stroke-width="1.5" marker-end="url(#arrowRed)"/>
  <line x1="250" y1="150" x2="200" y2="150" stroke="#e74c3c" stroke-width="1.5" marker-end="url(#arrowRed)"/>
  <line x1="250" y1="150" x2="300" y2="150" stroke="#e74c3c" stroke-width="1.5" marker-end="url(#arrowRed)"/>
  <text x="250" y="155" font-size="9" text-anchor="middle" fill="#e74c3c">P</text>
  <!-- Legend -->
  <rect x="320" y="260" width="15" height="10" fill="#1a5276" fill-opacity="0.3" stroke="#333" stroke-width="0.5"/>
  <text x="340" y="269" font-size="9" fill="#000">CFRP</text>
  <rect x="380" y="260" width="15" height="10" fill="#f5cba7" fill-opacity="0.6" stroke="#e67e22" stroke-width="0.5"/>
  <text x="400" y="269" font-size="9" fill="#000">HDPE Liner</text>
  <defs>
    <marker id="arrowRed" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto"><path d="M0,0 L8,3 L0,6" fill="#e74c3c"/></marker>
  </defs>
</svg>

**Figure 2.** Finite element mesh showing the axisymmetric model with boundary conditions. Mesh refinement is applied at the boss-cylinder junction.

### 2.1 Netting Analysis (Initial Estimate)

The minimum required CFRP thickness for hoop stress is estimated by netting analysis:

$$t_c = P_b \cdot D_i / (2 \cdot \sigma_f) = 1575 \times 0.35 / (2 \times 2550) = 10.8 \text{ mm}$$

The actual thickness of 26 mm includes a winding factor of 1.4 and accounts for helical layers at ±20° for axial reinforcement, plus a safety factor for manufacturing variability.

### 2.2 Progressive Damage Model

Fiber failure is predicted using the maximum stress criterion:

$$\sigma_1 / X_T \ge 1.0 \rightarrow \text{fiber rupture}$$

Matrix cracking is evaluated with the Hashin criterion:

$$(\sigma_2 / Y_T)^2 + (\tau_{12} / S_{12})^2 \ge 1.0 \rightarrow \text{matrix failure}$$

## 3. Results Summary

Predicted burst pressure: **1,842 bar** (exceeds requirement of 1,575 bar; safety margin = 17%)

Key findings:

- Maximum fiber stress at cylinder mid-section: σ₁ = 2,180 MPa (85.5% of ultimate)
- The liner yields during autofrettage, creating beneficial residual compressive stresses
- Fatigue life prediction: > 45,000 cycles (requirement: 11,250 cycles)

See Appendix A for detailed stress contour plots.
