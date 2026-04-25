FUNCTION_NAME ?= aws-cost-optimizer
REGION        ?= us-east-1
TF_DIR        := terraform

.PHONY: help install test package tf-init tf-plan tf-apply invoke clean

help:
	@echo "make install      install dev dependencies"
	@echo "make test         run pytest with moto"
	@echo "make package      zip src/ into dist/lambda.zip (done by Terraform too)"
	@echo "make tf-init      terraform init"
	@echo "make tf-plan      terraform plan (prompts for slack_webhook_url)"
	@echo "make tf-apply     terraform apply"
	@echo "make invoke       manually invoke Lambda and print response"
	@echo "make clean        remove dist/"

install:
	pip install -r requirements-dev.txt

test:
	pytest tests/ -v --tb=short

package:
	mkdir -p dist
	cd src && zip -r ../dist/lambda.zip .

tf-init:
	cd $(TF_DIR) && terraform init

tf-plan:
	cd $(TF_DIR) && terraform plan

tf-apply:
	cd $(TF_DIR) && terraform apply

invoke:
	aws lambda invoke \
	  --function-name $(FUNCTION_NAME) \
	  --region $(REGION) \
	  --log-type Tail \
	  /tmp/lambda-out.json \
	  --query 'LogResult' --output text | base64 -d
	@echo "\n--- response ---"
	@cat /tmp/lambda-out.json

clean:
	rm -rf dist/
