from shadowcr3_na.core.integrations import discover_integrations


def test_integrations_report_honest_availability(fake_nmap, fake_tshark, tmp_path):
    items = {i.key: i for i in discover_integrations(fake_nmap, fake_tshark, str(tmp_path / "no-wireshark"))}
    assert items["nmap"].available and items["nmap"].mode == "active" and items["nmap"].generates_traffic
    assert items["tshark"].available and items["tshark"].version == "4.2.2"
    assert not items["tshark"].generates_traffic
    assert not items["wireshark"].available
    assert items["suricata"].mode == "import" and items["zeek"].available
    assert not items["greenbone"].available and "not implemented" in items["greenbone"].status
    missing = {i.key: i for i in discover_integrations(str(tmp_path / "nope"), str(tmp_path / "nope"))}
    assert not missing["nmap"].available and not missing["tshark"].available
