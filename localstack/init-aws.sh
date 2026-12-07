#!/bin/bash
# LocalStack initialization script
# Runs when LocalStack starts to set up AWS resources

set -e

echo "Initializing LocalStack AWS resources..."

# Wait for LocalStack to be ready
awslocal() {
    aws --endpoint-url=http://localhost:4566 "$@"
}

# Create S3 buckets
echo "Creating S3 buckets..."
awslocal s3 mb s3://healthcare-ai-documents --region us-east-1
awslocal s3 mb s3://healthcare-ai-backups --region us-east-1
awslocal s3 mb s3://healthcare-ai-logs --region us-east-1

# Set bucket policies for public read on documents (if needed)
# awslocal s3api put-bucket-policy --bucket healthcare-ai-documents --policy '{
#   "Version": "2012-10-17",
#   "Statement": [
#     {
#       "Sid": "PublicReadGetObject",
#       "Effect": "Allow",
#       "Principal": "*",
#       "Action": "s3:GetObject",
#       "Resource": "arn:aws:s3:::healthcare-ai-documents/*"
#     }
#   ]
# }'

# Create Secrets Manager secrets
echo "Creating secrets..."
awslocal secretsmanager create-secret \
    --name healthcare-ai/db-password \
    --secret-string '{"username":"healthcare_user","password":"healthcare_dev_password"}' \
    --region us-east-1

awslocal secretsmanager create-secret \
    --name healthcare-ai/jwt-secret \
    --secret-string 'development-secret-key-change-in-production' \
    --region us-east-1

# Create SSM parameters
echo "Creating SSM parameters..."
awslocal ssm put-parameter \
    --name /healthcare-ai/database/url \
    --value "postgresql+asyncpg://healthcare_user:healthcare_dev_password@db:5432/healthcare_db" \
    --type SecureString \
    --region us-east-1

awslocal ssm put-parameter \
    --name /healthcare-ai/bedrock/model-id \
    --value "anthropic.claude-3-5-sonnet-20241022-v2:0" \
    --type String \
    --region us-east-1

awslocal ssm put-parameter \
    --name /healthcare-ai/bedrock/embedding-model-id \
    --value "amazon.titan-embed-text-v2:0" \
    --type String \
    --region us-east-1

# Create IAM roles for Bedrock (mock)
echo "Setting up IAM..."
awslocal iam create-role \
    --role-name BedrockServiceRole \
    --assume-role-policy-document '{
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"Service": "bedrock.amazonaws.com"},
                "Action": "sts:AssumeRole"
            }
        ]
    }' \
    --region us-east-1 2>/dev/null || true

echo "LocalStack initialization complete!"