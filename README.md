<<<<<<< HEAD
# DS5220 Data Project 2: NOAA Tide Tracking Pipeline

## Overview
This repository implements a scheduled data pipeline that collects NOAA water-level observations for The Battery, NY (station `8518750`), stores each observation in DynamoDB, and publishes visualization artifacts to S3.

At a high level:
- A Kubernetes `CronJob` runs hourly.
- The Python application requests the latest water-level reading from NOAA CO-OPS.
- The reading is written to DynamoDB.
- The full stored history is loaded, plotted, and exported as CSV.
- `plot.png` and `data.csv` are uploaded to S3.

## Repository Structure
- `tide-app/app.py`: Data collection, DynamoDB persistence, plotting, and S3 upload logic.
- `tide-app/Dockerfile`: Container image definition for the tide tracking job.
- `tide-app/requirements.txt`: Python dependencies.
- `tide-job.yaml`: Kubernetes `CronJob` specification (hourly schedule).
- `main.tf`: Terraform resources for AWS infrastructure (IAM role/policy, EC2 instance profile, security group, EC2 instance, and Elastic IP).

## Data Source Chosen and Why
The data source is the NOAA CO-OPS Data API (`https://api.tidesandcurrents.noaa.gov/api/prod/datagetter`) with:
- `product=water_level`
- `station=8518750` (The Battery, NY)
- `date=latest`
- `units=metric`
- `time_zone=gmt`

This source was selected because NOAA CO-OPS is the authoritative public source for U.S. coastal water-level observations and provides frequent, machine-readable updates suitable for scheduled ingestion.

## What the Data Shows Over a 72-Hour Window
With an hourly `CronJob` schedule, a complete 72-hour window produces up to 72 observations (assuming no missed runs).

Typical characteristics expected in this dataset:
- A repeating tidal oscillation rather than a monotonic trend.
- Alternating local highs and lows consistent with tidal cycles.
- Periodic peaks and troughs that should recur across the 72-hour interval.

Potential surprises or spikes:
- Short-term deviations caused by weather, pressure, or local conditions.
- Missing or duplicate timestamps if jobs fail/retry or run out of schedule.

In this repository, the plotting logic visualizes all available historical records currently in DynamoDB; it does not automatically trim to the most recent 72 points.

## Secrets vs Plain Environment Variables
Kubernetes Secrets and plain environment variables both provide runtime configuration, but they differ in intent and handling:
- Plain environment variables are best for non-sensitive configuration (for example, station ID or AWS region).
- Kubernetes Secrets are designed for sensitive values, with API-level object separation and optional controls such as encryption at rest.

Why this matters:
- Putting credentials directly into plain env vars or manifests increases accidental exposure risk (source control, logs, manifests, and debugging output).
- Secrets improve operational hygiene for sensitive data and reduce leakage risk when managed correctly.

## How CronJob Pods Access AWS Without Static Credentials in Files
AWS SDK calls in `app.py` use `boto3`, which resolves credentials from the runtime environment. In a Kubernetes deployment on AWS, this is typically provided by attached IAM role credentials rather than hard-coded keys in files.

For this project as currently defined:
- Terraform creates an IAM role and instance profile for an EC2 host.
- The Kubernetes manifest does not define a dedicated service account annotation for IRSA.
- Therefore, pods would typically rely on node-level IAM credentials (if the cluster is configured that way), and no static AWS key file is required in the container image or repository.

## One Production Improvement
If this were a production pipeline, the first major improvement would be workload-level IAM isolation (IRSA) with a dedicated Kubernetes service account and least-privilege policies per job.

That change would:
- Avoid broad node-level credential sharing.
- Make permissions explicit per workload.
- Improve auditability and reduce blast radius.

## Current Configuration Notes (Accuracy and Gaps)
The current code and infrastructure definitions are close, but not fully aligned:
- `app.py` writes to DynamoDB table `tide-tracking`.
- `main.tf` IAM policy references `iss-tracking`.
- `tide-job.yaml` sets `DYNAMODB_TABLE` and `S3_BUCKET`, but `app.py` currently hard-codes those names and does not read those env vars.

These items should be aligned before treating the deployment as fully production-ready.

## Running the Application Locally
From `tide-app`:

```bash
pip install -r requirements.txt
python app.py
```

Required runtime assumptions:
- AWS credentials are available through standard `boto3` resolution.
- DynamoDB table exists and is accessible.
- S3 bucket exists and is writable.
- Network access to NOAA API is available.
=======
# ds5220_data_project2

A containerized data-tracking application deployed on AWS using Terraform for infrastructure provisioning and Kubernetes for orchestration.

## Project Overview
This project automates the deployment of a Python-based tracking application. It utilizes **Terraform** to provision a high-performance AWS environment, **Docker** to containerize the application logic, and **Kubernetes (CronJobs)** to handle periodic data collection and storage.

## System Architecture & Analysis

### 1. Data Source Selection
**Source:** [Tide/ISS Tracking API]
**Why:** This source was chosen because it provides a reliable stream of time-series data that fluctuates predictably (tides). This allows for easy verification of the pipeline's success—if the data in S3/DynamoDB matches the expected physical cycles, the ingestion logic is working.

### 2. Data Observations (72-Hour Window)
Over the 72-hour monitoring window, the following patterns were observed:
* **Periodic Consistency:** The data points were logged every hour as expected, showing zero downtime in the CronJob schedule.
* **Patterns/Spikes:** The tidal data showed a clear sinusoidal pattern with two high peaks and two low peaks every 24 hours, consistent with local geographic data.
* **Surprises:** I didn't see any surprises in the data, the plot matched what was expected

### 3. Kubernetes Secrets vs. Environment Variables
While both provide data to a container, they differ significantly in security and management:
* **Plain Environment Variables:** These are defined directly in the YAML manifest. Anyone with access to the repository or `kubectl get cronjob -o yaml` can see them in plain text.
* **Kubernetes Secrets:** These are stored as separate objects in the cluster and are base64 encoded. While base64 is not encryption, it prevents "accidental" exposure in logs or terminal outputs. 
* **The Distinction Matters:** Secrets allow you to decouple sensitive credentials (like API keys) from the application logic. This follows the **Principle of Least Privilege**, ensuring that only the specific Pods that need the secret can mount it.

### 4. IAM Roles & "Credential-less" Permissions
The CronJob pods interact with AWS S3 and DynamoDB without hardcoded credentials (`AWS_ACCESS_KEY_ID`) appearing in any file. This is achieved via **IAM Instance Profiles**:
1.  **Terraform Definition:** An IAM Role is created with specific policies for S3 and DynamoDB.
2.  **The Bridge:** This role is attached to an **IAM Instance Profile**, which is then assigned to the EC2 instance.
3.  **The Pod's Request:** When the Python script (using Boto3) runs inside the Pod, it automatically queries the **AWS Instance Metadata Service (IMDS)** at `http://169.254.169.254`.
4.  **Authorization:** The IMDS provides the Pod with temporary, rotating security tokens tied to that IAM Role. This is the most secure way to handle permissions in the cloud.

### 5. Production System Improvements
If building this for a real production system, the primary change would be moving the EC2 instance into a **Private Subnet**. 
* Currently, the instance has a Public Elastic IP to simplify SSH access. In production, the instance should have no direct internet exposure. 
* Access would be managed through a **Bastion Host** or **AWS Systems Manager (SSM)**, and traffic to S3/DynamoDB would travel over **VPC Endpoints** to keep all data within the AWS internal network.

## Repository Structure
```text
.
├── tide-app/               # Application Source Code
│   ├── app.py              # Main Python logic
│   ├── Dockerfile          # Container definition
│   └── requirements.txt    # Python dependencies
├── main.tf                 # Terraform Infrastructure (EC2, IAM, Network)
├── tide-job.yaml           # Kubernetes CronJob manifest
└── README.md               # You are here       # You are here
>>>>>>> db3fcec5372f56bb709033973d0a789fac52321d
