import boto3
import pandas as pd
import io

s3 = boto3.client('s3')
"""an S3 triggered Lambda function to convert CSV to Parquet and upload to S3  (Vulnerability Module Converter)"""
def lambda_handler(event, context):
    try:
        # Extract event details
        record = event['Records'][0]
        bucket = record['s3']['bucket']['name']
        key = record['s3']['object']['key']

        
        if not key.endswith('.csv') or 'ECR/raw/' not in key:
            print(f" Skipping file: {key}")
            return {'statusCode': 200, 'body': 'File skipped'}

        print(f" Triggered by upload: s3://{bucket}/{key}")

       
        account_id = key.split('/')[0]
        print(f" Detected account ID: {account_id}")

        # Download CSV
        csv_obj = s3.get_object(Bucket=bucket, Key=key)
        df = pd.read_csv(csv_obj['Body'], low_memory=False)
        print(f" CSV loaded: {len(df):,} rows × {len(df.columns)} columns")

        buffer = io.BytesIO()
        df.to_parquet(buffer, engine='pyarrow', compression='snappy', index=False)

        # Define result key 
        parquet_key = f"{account_id}/ECR/result/vulnerability_findings.parquet"

        # Upload Parquet to S3
        s3.put_object(Bucket=bucket, Key=parquet_key, Body=buffer.getvalue())
        print(f"Parquet uploaded to s3://{bucket}/{parquet_key}")

        return {
            'statusCode': 200,
            'body': f"Converted {key} → {parquet_key}"
        }

    except pd.errors.EmptyDataError:
        print(" Error: Empty CSV file")
        return {'statusCode': 400, 'body': 'Empty CSV'}

    except Exception as e:
        print(f" Conversion failed: {e}")
        return {'statusCode': 500, 'body': str(e)}
