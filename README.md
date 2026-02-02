# 🚚 Smart Logistics Optimization System (Enterprise Edition)

![Rust](https://img.shields.io/badge/Rust-000000?style=for-the-badge&logo=rust&logoColor=white) ![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white) ![Gurobi](https://img.shields.io/badge/Solver-Gurobi_Optimization-red?style=for-the-badge) ![Tauri](https://img.shields.io/badge/Tauri-24C8D5?style=for-the-badge&logo=tauri&logoColor=white)

## 🚀 Overview
**Smart Logistics Optimization System** is an industrial-grade desktop platform designed to solve complex **Vehicle Routing Problems (VRP)** and logistics challenges. 

Unlike standard solutions that rely on heuristic approximations, this engine leverages the power of **Gurobi Optimizer**, the world's fastest mathematical programming solver, to guarantee optimal routing solutions under strict constraints.

## ✨ Key Capabilities
*   **Mathematical Precision**: Uses Gurobi to solve Mixed-Integer Programming (MIP) models for mathematically optimal routes.
*   **Hard Constraints Engine**: Handles complex real-world rules (e.g., time windows, vehicle capacity, driver breaks, exclusion zones).
*   **High-Performance UI**: Frontend built with **Tauri + React**, offering a native desktop experience with minimal resource footprint compared to Electron.
*   **Simulation Backend**: Includes a Python-based simulation layer to "stress test" routes before deployment.

## 🛠️ Technology Stack
*   **Optimization Kernel**: Python + **Gurobi Optimizer** (MIP Solver).
*   **Desktop Architecture**: Rust (Tauri) for secure, low-level OS interaction.
*   **Frontend**: React (TypeScript) for dynamic map visualization.

## 📦 Installation & Requirements
**Note**: This software requires a valid **Gurobi License** to run the optimization kernel.

```bash
# Clone the repository
git clone https://github.com/rodrigope12/smart-logistics-optimization-system.git

# 1. Setup Backend (Python)
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Setup Frontend (Tauri/Node)
cd ../frontend_src-tauri
npm install
npm run tauri dev
```

---
*Developed by **[Rodrigope12](https://github.com/rodrigope12)**. Part of professional portfolio.*
