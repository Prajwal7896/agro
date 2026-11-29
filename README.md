# AgroSage 🌱

**An AI-powered agricultural platform connecting farmers, buyers, and agricultural services through a unified digital ecosystem.**

AgroSage is a full-stack agriculture technology platform built using FastAPI, PostgreSQL, SQLAlchemy, HTML, CSS, JavaScript, and PyTorch. It combines an agricultural marketplace, farm management, inventory, logistics, product traceability, financial services, sustainability features, and AI-assisted crop disease detection.

**Live Website:** https://agrosage-5b7y.onrender.com

**GitHub Repository:** https://github.com/Prajwal7896/agro

---

## 📌 Table of Contents

1. Project Overview
2. Key Features
3. User Roles
4. Technology Stack
5. System Architecture
6. Project Structure
7. Installation and Setup
8. Environment Variables
9. Running the Application
10. API Modules
11. AI Crop Disease Detection
12. Database
13. Security
14. Testing
15. Deployment
16. Future Scope
17. Contributing
18. License

---

## 🌾 Project Overview

AgroSage aims to bring essential agricultural services into one digital platform.

The platform provides:

- Agricultural product marketplace.
- Farmer and buyer registration and authentication.
- Product and inventory management.
- Shopping cart and checkout.
- Order and payment management.
- AI-based crop disease detection.
- Agricultural product recommendations.
- Farm management.
- Logistics and product traceability.
- Finance and sustainability management.
- Community and social features.
- Administrative dashboard.

The objective is to improve agricultural accessibility, simplify agricultural commerce, and provide technology-assisted agricultural support.

---

## 🚀 Key Features

### 1. Agricultural Marketplace

- Agricultural product listings.
- Product category management.
- Product descriptions and pricing.
- Product image support.
- Stock and availability management.
- Farmer product management.
- Buyer product discovery.

### 2. Farmer Management

- Farmer registration and authentication.
- Farmer profile management.
- Product listing management.
- Inventory-related operations.
- Marketplace participation.

### 3. Buyer Management

- Buyer registration and login.
- Product browsing.
- Shopping cart.
- Cart item management.
- Delivery address management.
- Checkout and order placement.

### 4. Admin Dashboard

Administrative modules include:

- User management.
- Product management.
- Order management.
- Inventory management.
- Payment management.
- Review management.
- Reports.
- Farm management.
- Logistics.
- Traceability.
- Finance.
- Carbon and sustainability.

### 5. AI Crop Disease Detection

- Crop image upload.
- Image format and size validation.
- Deep learning-based image prediction.
- Disease classification.
- Healthy crop identification.
- Disease-related product recommendations.

### 6. Product Traceability

Provides functionality for managing agricultural product traceability and supply-chain information.

### 7. Logistics Management

Supports logistics-related workflows for agricultural product movement and delivery.

### 8. Finance Management

Includes finance-related functionality for agricultural operations.

### 9. Carbon and Sustainability

Includes a dedicated module for carbon and sustainability-related agricultural workflows.

### 10. Community and Social Platform

Provides a community/social section for agricultural users.

---

## 👥 User Roles

| Role | Responsibilities |
|---|---|
| Farmer | Manage agricultural products and participate in marketplace workflows |
| Buyer | Discover products, manage cart, and purchase products |
| Admin | Manage users, products, orders, payments, reports, and platform operations |

---

## 💻 Technology Stack

| Category | Technology |
|---|---|
| Frontend | HTML5 |
| Styling | CSS3 |
| Frontend Logic | JavaScript |
| Backend | Python |
| Backend Framework | FastAPI |
| API Server | Uvicorn |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Driver | Psycopg |
| Data Validation | Pydantic |
| Authentication | JWT |
| Password Hashing | Passlib, bcrypt |
| Session Management | Starlette SessionMiddleware |
| AI Framework | PyTorch |
| Computer Vision | TorchVision |
| Image Processing | Pillow |
| Templates | Jinja2 |
| Payment Integration | Razorpay SDK |
| Deployment | Render |
| Version Control | Git and GitHub |
| Automation | GitHub Actions |

---

## 🏗️ System Architecture

```text
                    AgroSage Web Application
                              |
                    HTML / CSS / JavaScript
                              |
                       FastAPI Backend
                              |
       +----------------------+----------------------+
       |           |          |          |           |
   Authentication Marketplace Admin    Crop AI    Other Modules
       |           |          |          |           |
       +-----------+----------+----------+-----------+
                              |
                         SQLAlchemy
                              |
                          PostgreSQL
