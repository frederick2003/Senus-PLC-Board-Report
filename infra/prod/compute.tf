# Latest Amazon Linux 2023 (x86_64), from AWS's public SSM parameter.
data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "aws_instance" "host" {
  ami                    = data.aws_ssm_parameter.al2023.insecure_value
  instance_type          = var.instance_type
  subnet_id              = data.aws_subnet.default.id
  vpc_security_group_ids = [aws_security_group.host.id]
  iam_instance_profile   = aws_iam_instance_profile.host.name

  # No key_name: operator access is SSM Session Manager only (AC-2, ADR-0009).

  # "standard" credits: a sustained CPU spike is throttled instead of billed (cost guard).
  credit_specification {
    cpu_credits = "standard"
  }

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required" # IMDSv2 only (AC-2)
    # 2 hops so containers on the Docker bridge can use the instance role.
    http_put_response_hop_limit = 2
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 20
    encrypted             = true
    delete_on_termination = true
  }

  user_data = file("${path.module}/user_data.sh")

  lifecycle {
    # Postgres lives on the root volume. A newer AMI in the SSM parameter, or a different
    # subnet lookup, must not replace the instance (and its data) on the next apply.
    # Replace it deliberately with -replace, after a dump.
    ignore_changes = [ami, subnet_id]
  }

  tags = {
    Name = "senus-prod"
  }
}
