# Advanced Control Theory for Robotic Manipulators

## 1. Dynamics of a 6-DOF Manipulator

The equations of motion for a rigid-body manipulator with n degrees of freedom are given by:

$$M(q)\ddot{q} + C(q, \dot{q})\dot{q} + g(q) = \tau$$

where:
- $M(q) \in \mathbb{R}^{n \times n}$ is the symmetric positive-definite inertia matrix
- $C(q, \dot{q}) \in \mathbb{R}^{n \times n}$ represents Coriolis and centrifugal effects
- $g(q) \in \mathbb{R}^n$ is the gravity vector
- $\tau \in \mathbb{R}^n$ is the vector of applied joint torques

### 1.1 Computed Torque Control

The computed torque method achieves exact linearization through feedback:

$$\tau = M(q)\left(\ddot{q}_d + K_v \dot{e} + K_p e\right) + C(q, \dot{q})\dot{q} + g(q)$$

where $e = q_d - q$ is the tracking error. This yields the closed-loop error dynamics:

$$\ddot{e} + K_v \dot{e} + K_p e = 0$$

### 1.2 Stability Analysis

**Theorem 1** (Lyapunov Stability). *Consider the Lyapunov candidate function:*

$$V = \frac{1}{2}\dot{q}^T M(q)\dot{q} + \frac{1}{2}e^T K_p e$$

*If $K_p > 0$ and $K_v > 0$, then $\dot{V} \leq 0$ and the equilibrium $e = 0$, $\dot{e} = 0$ is asymptotically stable.*

**Proof.** Differentiating V along system trajectories and exploiting the skew-symmetry of $\dot{M} - 2C$:

$$\dot{V} = -\dot{q}^T K_v \dot{q} \leq 0 \quad \square$$

## 2. Denavit-Hartenberg Parameters

The kinematic configuration is defined by the DH parameters listed below.

| Joint i | θᵢ (°) | dᵢ (mm) | aᵢ (mm) | αᵢ (°) | Joint Type |
|:---:|:---:|---:|---:|:---:|:---|
| 1 | θ₁* | 400 | 0 | -90 | Revolute |
| 2 | θ₂* | 0 | 300 | 0 | Revolute |
| 3 | θ₃* | 0 | 50 | -90 | Revolute |
| 4 | θ₄* | 350 | 0 | 90 | Revolute |
| 5 | θ₅* | 0 | 0 | -90 | Revolute |
| 6 | θ₆* | 80 | 0 | 0 | Revolute |

**Table 3.** DH parameters for the 6-DOF manipulator. Asterisk (*) denotes variable joints.

## 3. Workspace Analysis

<svg width="400" height="400" viewBox="0 0 400 400" xmlns="http://www.w3.org/2000/svg">
  <!-- Coordinate axes -->
  <line x1="200" y1="380" x2="200" y2="20" stroke="#000" stroke-width="1.5" marker-end="url(#arrowK)"/>
  <line x1="20" y1="200" x2="380" y2="200" stroke="#000" stroke-width="1.5" marker-end="url(#arrowK)"/>
  <text x="385" y="205" font-size="12" fill="#000">x</text>
  <text x="205" y="15" font-size="12" fill="#000">z</text>
  <!-- Reachable workspace (outer) -->
  <ellipse cx="200" cy="200" rx="160" ry="150" fill="#cce5ff" fill-opacity="0.4" stroke="#0066cc" stroke-width="1.5"/>
  <!-- Dexterous workspace (inner) -->
  <ellipse cx="200" cy="185" rx="90" ry="80" fill="#d4edda" fill-opacity="0.5" stroke="#28a745" stroke-width="1.5" stroke-dasharray="6,3"/>
  <!-- Robot base -->
  <rect x="185" y="195" width="30" height="10" fill="#333"/>
  <!-- Robot arm sketch -->
  <line x1="200" y1="195" x2="200" y2="130" stroke="#555" stroke-width="4" stroke-linecap="round"/>
  <line x1="200" y1="130" x2="270" y2="100" stroke="#555" stroke-width="3" stroke-linecap="round"/>
  <line x1="270" y1="100" x2="300" y2="130" stroke="#555" stroke-width="2.5" stroke-linecap="round"/>
  <circle cx="200" cy="195" r="4" fill="#e74c3c"/>
  <circle cx="200" cy="130" r="3.5" fill="#e74c3c"/>
  <circle cx="270" cy="100" r="3" fill="#e74c3c"/>
  <circle cx="300" cy="130" r="2.5" fill="#333"/>
  <!-- Legend -->
  <rect x="240" y="330" width="20" height="12" fill="#cce5ff" fill-opacity="0.4" stroke="#0066cc" stroke-width="1"/>
  <text x="265" y="341" font-size="9" fill="#000">Reachable (4.23 m³)</text>
  <rect x="240" y="350" width="20" height="12" fill="#d4edda" fill-opacity="0.5" stroke="#28a745" stroke-width="1" stroke-dasharray="4,2"/>
  <text x="265" y="361" font-size="9" fill="#000">Dexterous (1.87 m³)</text>
  <!-- Origin label -->
  <text x="208" y="215" font-size="9" fill="#000">O</text>
  <defs>
    <marker id="arrowK" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto"><path d="M0,0 L8,3 L0,6" fill="#000"/></marker>
  </defs>
</svg>

**Figure 3.** Cross-section of the reachable workspace in the xz-plane. The dexterous workspace (inner boundary) represents poses achievable with arbitrary end-effector orientation.

The workspace volume was computed using a Monte Carlo method with 10⁶ random joint configurations:

$$W_{reach} = 4.23 \text{ m}^3, \quad W_{dext} = 1.87 \text{ m}^3$$

## 4. Trajectory Planning

### 4.1 Minimum-Jerk Trajectory

For smooth point-to-point motion, a fifth-order polynomial is used:

$$q(t) = q_0 + (q_f - q_0)\left(10s^3 - 15s^4 + 6s^5\right), \quad s = \frac{t}{T}$$

This minimizes the cost functional:

$$J = \int_0^T \left\| \frac{d^3 q}{dt^3} \right\|^2 dt$$

### 4.2 Via-Point Interpolation

| Segment | Duration (s) | Max Velocity (rad/s) | Max Acceleration (rad/s²) |
|:---:|---:|---:|---:|
| P₀ → P₁ | 1.2 | 2.45 | 8.12 |
| P₁ → P₂ | 0.8 | 3.71 | 12.36 |
| P₂ → P₃ | 1.5 | 1.89 | 5.04 |
| P₃ → P₄ | 0.6 | 4.02 | 15.88 |

**Table 4.** Trajectory segment parameters satisfying joint velocity and acceleration limits.

## 5. Experimental Validation

<svg width="480" height="250" viewBox="0 0 480 250" xmlns="http://www.w3.org/2000/svg">
  <!-- Chart area -->
  <rect x="50" y="20" width="400" height="180" fill="#fafafa" stroke="#ccc" stroke-width="0.5"/>
  <!-- Axes -->
  <line x1="50" y1="200" x2="450" y2="200" stroke="#000" stroke-width="1"/>
  <line x1="50" y1="20" x2="50" y2="200" stroke="#000" stroke-width="1"/>
  <!-- X label -->
  <text x="250" y="230" font-size="10" text-anchor="middle" fill="#000">Time (s)</text>
  <!-- Y label -->
  <text x="15" y="115" font-size="10" text-anchor="middle" fill="#000" transform="rotate(-90 15 115)">Position Error (rad)</text>
  <!-- Grid -->
  <line x1="50" y1="110" x2="450" y2="110" stroke="#eee" stroke-width="0.5"/>
  <line x1="50" y1="65" x2="450" y2="65" stroke="#eee" stroke-width="0.5"/>
  <line x1="50" y1="155" x2="450" y2="155" stroke="#eee" stroke-width="0.5"/>
  <!-- Y ticks -->
  <text x="45" y="204" font-size="8" text-anchor="end" fill="#000">0</text>
  <text x="45" y="114" font-size="8" text-anchor="end" fill="#000">0.02</text>
  <text x="45" y="24" font-size="8" text-anchor="end" fill="#000">0.04</text>
  <!-- X ticks -->
  <text x="50" y="215" font-size="8" text-anchor="middle" fill="#000">0</text>
  <text x="150" y="215" font-size="8" text-anchor="middle" fill="#000">1</text>
  <text x="250" y="215" font-size="8" text-anchor="middle" fill="#000">2</text>
  <text x="350" y="215" font-size="8" text-anchor="middle" fill="#000">3</text>
  <text x="450" y="215" font-size="8" text-anchor="middle" fill="#000">4</text>
  <!-- Joint 1 error (blue) -->
  <polyline points="50,200 80,185 110,160 140,130 170,100 200,85 230,95 260,120 290,150 320,170 350,185 380,192 410,197 440,199" fill="none" stroke="#0066cc" stroke-width="1.5"/>
  <!-- Joint 2 error (red) -->
  <polyline points="50,200 80,180 110,145 140,100 170,60 200,55 230,70 260,110 290,145 320,168 350,183 380,193 410,198 440,200" fill="none" stroke="#e74c3c" stroke-width="1.5"/>
  <!-- Joint 3 error (green) -->
  <polyline points="50,200 80,190 110,175 140,155 170,140 200,135 230,145 260,160 290,175 320,185 350,192 380,196 410,199 440,200" fill="none" stroke="#28a745" stroke-width="1.5"/>
  <!-- Peak annotation -->
  <line x1="200" y1="55" x2="200" y2="40" stroke="#e74c3c" stroke-width="0.5" stroke-dasharray="2,2"/>
  <text x="205" y="38" font-size="8" fill="#e74c3c">0.032 rad (Joint 2)</text>
  <!-- Legend -->
  <line x1="300" y1="12" x2="320" y2="12" stroke="#0066cc" stroke-width="1.5"/>
  <text x="325" y="15" font-size="8" fill="#000">Joint 1</text>
  <line x1="360" y1="12" x2="380" y2="12" stroke="#e74c3c" stroke-width="1.5"/>
  <text x="385" y="15" font-size="8" fill="#000">Joint 2</text>
  <line x1="420" y1="12" x2="440" y2="12" stroke="#28a745" stroke-width="1.5"/>
  <text x="445" y="15" font-size="8" fill="#000">Joint 3</text>
</svg>

**Figure 4.** Joint tracking errors during a pick-and-place trajectory. Maximum position error is 0.032 rad (1.8°) at joint 2 during the acceleration phase.

### Notes

¹ All experiments were conducted on a KUKA KR 6 R900 industrial robot with a controller cycle time of 4 ms.

² The inertia parameters were identified using the method of Atkeson et al. (1986), achieving a relative error below 5% for all links.

³ Real-time computation was performed on an Intel Core i7-12700H with the control loop running under a PREEMPT_RT Linux kernel.
