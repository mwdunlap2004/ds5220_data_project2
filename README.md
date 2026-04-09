# ds5220_data_project2

A containerized data-tracking application deployed on AWS using Terraform for infrastructure provisioning and Kubernetes for orchestration.

## 📋 Project Overview
This project automates the deployment of a Python-based tracking application. It utilizes **Terraform** to provision a high-performance AWS environment, **Docker** to containerize the application logic, and **Kubernetes (CronJobs)** to handle periodic data collection and storage.

The application interacts with:
* **Amazon S3**: To store generated website/data assets.
* **Amazon DynamoDB**: To log tracking events in the `iss-tracking` table.

## 🧠 How the System Works
This project implements a cloud-native, stateless architecture. The components are decoupled so the infrastructure can be destroyed and recreated at any time without data loss.

### Architecture Breakdown

1.  **Infrastructure Layer (`main.tf`):**
    * Terraform provisions an EC2 host running Ubuntu 24.04 and K3s (a lightweight Kubernetes distribution).
    * **Security Groups** act as a virtual firewall, blocking all traffic except required ports (`22`, `80`, `8000`, `8080`).
    * An **Elastic IP** provides a consistent public address that persists even if the instance is stopped.
    * **IAM Instance Profile:** This is critical for security. It allows the EC2 instance to "assume a role" with specific permissions for S3 and DynamoDB. The Python application uses this role to authenticate with AWS, eliminating the need to store sensitive access keys inside the code or container image.

2.  **Application & Container Layer (`tide-app/`):**
    * The Python application (`app.py`) utilizes the **Boto3** library to interact with AWS services. It uses environment variables (set in the Kubernetes manifest) for configuration (bucket names, regions), making the code portable.
    * The `Dockerfile` packages the application runtime and dependencies. It is built using the `--platform linux/amd64` flag to ensure the final binary image is compatible with the Intel/AMD CPUs used by AWS `t3.large` instances.

3.  **Orchestration Layer (`tide-job.yaml`):**
    * Kubernetes manages the lifecycle of the application.
    * A **CronJob controller** is defined to automatically trigger the application every 15 minutes.
    * When triggered, a **Pod** (the smallest deployable Kubernetes object) is created just long enough to execute the script.
    * The `imagePullPolicy: Always` ensures that every execution uses the latest version of the image pushed to the GitHub Container Registry.

### Execution Data Flow

1.  **Trigger:** The Kubernetes CronJob hits the 15-minute scheduled time.
2.  **Pull:** The EC2 node pulls the compiled AMD64 image from the **GitHub Container Registry (GHCR)**.
3.  **Execute:** The Pod starts, and the Python script begins running.
4.  **Authenticate:** Boto3 requests a temporary security token from the EC2 Instance Metadata Service using the assigned IAM Role.
5.  **Process:** The script fetches external tracking data, processes it, and generates output.
6.  **Store:** The script uploads the final data to **S3** and logs the execution event to **DynamoDB**.
7.  **Terminate:** The script completes successfully, and Kubernetes terminates the Pod until the next scheduled run.

## 📂 Repository Structure
```text
.
├── tide-app/               # Application Source Code
│   ├── app.py              # Main Python logic
│   ├── Dockerfile          # Container definition
│   └── requirements.txt    # Python dependencies
├── main.tf                 # Terraform Infrastructure (EC2, IAM, Network)
├── tide-job.yaml           # Kubernetes CronJob manifest
└── README.md               # You are here
