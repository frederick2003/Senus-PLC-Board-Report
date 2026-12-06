# The default VPC and one of its public subnets (spec 003, "Decisions in this spec").

data "aws_vpc" "default" {
  default = true
}

# Pinned to one AZ's default subnet, so the instance (and Postgres on its root volume) never
# moves because the subnet list changed.
data "aws_subnet" "default" {
  vpc_id            = data.aws_vpc.default.id
  availability_zone = var.availability_zone
  default_for_az    = true
}

resource "aws_security_group" "host" {
  name        = "senus-prod-host"
  description = "Senus prod host: HTTP and HTTPS in (Caddy), all out. No SSH (SSM only, ADR-0009)."
  vpc_id      = data.aws_vpc.default.id
}

# AC-2: the only inbound rules are TCP 80 and 443.
resource "aws_vpc_security_group_ingress_rule" "web" {
  for_each = {
    http-ipv4  = { port = 80, cidr_ipv4 = "0.0.0.0/0", cidr_ipv6 = null }
    https-ipv4 = { port = 443, cidr_ipv4 = "0.0.0.0/0", cidr_ipv6 = null }
    http-ipv6  = { port = 80, cidr_ipv4 = null, cidr_ipv6 = "::/0" }
    https-ipv6 = { port = 443, cidr_ipv4 = null, cidr_ipv6 = "::/0" }
  }

  security_group_id = aws_security_group.host.id
  description       = each.key
  ip_protocol       = "tcp"
  from_port         = each.value.port
  to_port           = each.value.port
  cidr_ipv4         = each.value.cidr_ipv4
  cidr_ipv6         = each.value.cidr_ipv6
}

resource "aws_vpc_security_group_egress_rule" "all" {
  for_each = {
    all-ipv4 = { cidr_ipv4 = "0.0.0.0/0", cidr_ipv6 = null }
    all-ipv6 = { cidr_ipv4 = null, cidr_ipv6 = "::/0" }
  }

  security_group_id = aws_security_group.host.id
  description       = each.key
  ip_protocol       = "-1"
  cidr_ipv4         = each.value.cidr_ipv4
  cidr_ipv6         = each.value.cidr_ipv6
}

# Keeps the URL (<eip-with-dashes>.sslip.io) stable across stop/start.
resource "aws_eip" "host" {
  domain   = "vpc"
  instance = aws_instance.host.id
}
