#!/usr/bin/env bash
# =============================================================================
# Healthcare AI Agent UI - AWS S3 + CloudFront Deployment Script
# =============================================================================
# This script deploys the static frontend UI to AWS S3 and creates a CloudFront
# distribution for HTTPS and global CDN delivery.
#
# Prerequisites:
#   - AWS CLI installed and configured (aws configure)
#   - S3 bucket created (or script will create it)
#   - CloudFront permissions available
# =============================================================================
set -euo pipefail

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
BUCKET_NAME="${BUCKET_NAME:-my-healthcare-ui}"
AWS_REGION="${AWS_REGION:-us-east-1}"
UI_DIR="$(cd "$(dirname "$0")" && pwd)/ui"
DISTRIBUTION_COMMENT="Healthcare AI Agent UI - $(date +%Y-%m-%d)"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info()  { echo -e "${BLUE}[INFO]${NC}  $*"; }
log_ok()    { echo -e "${GREEN}[OK]${NC}    $*"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
log_error() { echo -e "${RED}[ERROR]${NC} $*" >&2; }

# -----------------------------------------------------------------------------
# Pre-flight checks
# -----------------------------------------------------------------------------
check_aws_cli() {
    if ! command -v aws &>/dev/null; then
        log_error "AWS CLI is not installed. Please install it: https://aws.amazon.com/cli/"
        exit 1
    fi
    log_ok "AWS CLI found"
}

check_ui_dir() {
    if [ ! -d "$UI_DIR" ]; then
        log_error "UI directory not found: $UI_DIR"
        exit 1
    fi
    if [ ! -f "$UI_DIR/index.html" ]; then
        log_error "index.html not found in $UI_DIR"
        exit 1
    fi
    log_ok "UI directory verified: $UI_DIR"
}

# -----------------------------------------------------------------------------
# S3 Bucket
# -----------------------------------------------------------------------------
create_or_update_bucket() {
    log_info "Checking S3 bucket: $BUCKET_NAME (region: $AWS_REGION)"

    if aws s3api head-bucket --bucket "$BUCKET_NAME" 2>/dev/null; then
        log_ok "Bucket already exists: $BUCKET_NAME"
    else
        log_info "Creating S3 bucket: $BUCKET_NAME"
        if [ "$AWS_REGION" = "us-east-1" ]; then
            aws s3 mb "s3://$BUCKET_NAME" --region "$AWS_REGION"
        else
            aws s3 mb "s3://$BUCKET_NAME" --region "$AWS_REGION" \
                --create-bucket-configuration LocationConstraint="$AWS_REGION"
        fi
        log_ok "Bucket created: $BUCKET_NAME"
    fi
}

enable_static_hosting() {
    log_info "Enabling static website hosting on bucket: $BUCKET_NAME"
    aws s3 website "s3://$BUCKET_NAME" \
        --index-document index.html \
        --error-document index.html
    log_ok "Static website hosting enabled"
}

set_bucket_policy() {
    log_info "Setting public read policy on bucket: $BUCKET_NAME"
    cat > /tmp/bucket-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicReadGetObject",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::$BUCKET_NAME/*"
    }
  ]
}
EOF
    aws s3api put-bucket-policy --bucket "$BUCKET_NAME" --policy file:///tmp/bucket-policy.json
    log_ok "Public read policy applied"
}

upload_files() {
    log_info "Uploading UI files to S3 bucket: $BUCKET_NAME"
    aws s3 sync "$UI_DIR/" "s3://$BUCKET_NAME/" \
        --delete \
        --cache-control "max-age=3600" \
        --exclude "*.sh" \
        --exclude "README.md" \
        --exclude "deploy-aws.sh"
    log_ok "UI files uploaded successfully"
}

# -----------------------------------------------------------------------------
# CloudFront
# -----------------------------------------------------------------------------
create_cloudfront_distribution() {
    log_info "Creating CloudFront distribution..."

    local origin_domain="${BUCKET_NAME}.s3.${AWS_REGION}.amazonaws.com"

    cat > /tmp/cf-config.json <<EOF
{
  "Comment": "${DISTRIBUTION_COMMENT}",
  "Origins": {
    "Quantity": 1,
    "Items": [
      {
        "Id": "S3-${BUCKET_NAME}",
        "DomainName": "${origin_domain}",
        "S3OriginConfig": {
          "OriginAccessIdentity": ""
        }
      }
    ]
  },
  "DefaultCacheBehavior": {
    "TargetOriginId": "S3-${BUCKET_NAME}",
    "ViewerProtocolPolicy": "redirect-to-https",
    "AllowedMethods": {
      "Quantity": 2,
      "Items": ["GET", "HEAD"],
      "CachedMethods": {
        "Quantity": 2,
        "Items": ["GET", "HEAD"]
      }
    },
    "Compress": true,
    "ForwardedValues": {
      "QueryString": false,
      "Cookies": {
        "Forward": "none"
      }
    }
  },
  "CustomErrorResponses": {
    "Quantity": 1,
    "Items": [
      {
        "ErrorCode": 404,
        "ResponsePagePath": "/index.html",
        "ResponseCode": 200,
        "ErrorCachingMinTTL": 300
      }
    ]
  },
  "Enabled": true,
  "PriceClass": "PriceClass_100"
}
EOF

    local dist_result
    dist_result=$(aws cloudfront create-distribution \
        --distribution-config file:///tmp/cf-config.json \
        --output json)

    local dist_id domain_name
    dist_id=$(echo "$dist_result" | jq -r '.Distribution.Id')
    domain_name=$(echo "$dist_result" | jq -r '.Distribution.DomainName')

    log_ok "CloudFront distribution created: $dist_id"
    log_ok "Distribution domain: $domain_name"
    log_warn "NOTE: CloudFront distribution deployment takes 15-20 minutes to propagate globally."

    echo ""
    echo "=================================================================="
    echo "DEPLOYMENT COMPLETE"
    echo "=================================================================="
    echo "S3 Bucket:        s3://$BUCKET_NAME"
    echo "S3 Website URL:   http://${BUCKET_NAME}.s3-website-${AWS_REGION}.amazonaws.com"
    echo "CloudFront URL:   https://${domain_name}"
    echo "Distribution ID:  $dist_id"
    echo "=================================================================="
    echo ""
    echo "Next steps:"
    echo "1. Wait for CloudFront distribution status to change from 'InProgress' to 'Deployed'"
    echo "2. Add a CNAME record in Route 53 pointing your domain to: ${domain_name}"
    echo "3. (Optional) Request an SSL certificate via AWS Certificate Manager for your custom domain"
    echo ""
}

# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------
main() {
    echo "=================================================================="
    echo "Healthcare AI Agent UI - AWS Deployment"
    echo "=================================================================="
    echo ""

    check_aws_cli
    check_ui_dir

    echo ""
    log_info "Configuration:"
    echo "  Bucket Name: $BUCKET_NAME"
    echo "  AWS Region:  $AWS_REGION"
    echo "  UI Directory: $UI_DIR"
    echo ""

    read -rp "Proceed with deployment? (y/N): " confirm
    if [[ ! "$confirm" =~ ^[Yy]$ ]]; then
        log_warn "Deployment cancelled by user."
        exit 0
    fi

    create_or_update_bucket
    enable_static_hosting
    set_bucket_policy
    upload_files
    create_cloudfront_distribution
}

main "$@"