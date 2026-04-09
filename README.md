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
