"""Shared AWS / Bedrock client."""
import boto3
from app import config

session = boto3.Session(region_name=config.AWS_REGION)
bedrock = session.client("bedrock-runtime")
