#!/usr/bin/env python
# SPDX-License-Identifier: GPL-2.0-or-later
"""
bgpd tested the use-underlays-nexthop-weight option with a value (3) that is
also the mask of the two MED flags. With a MED option on, the running config
showed use-underlays-nexthop-weight, and "no use-underlays-nexthop-weight"
cleared both bgp always-compare-med and bgp deterministic-med.
"""

import os
import sys
from functools import partial

import pytest

CWD = os.path.dirname(os.path.realpath(__file__))
sys.path.append(os.path.join(CWD, "../"))

# pylint: disable=C0413
from lib import topotest
from lib.topogen import Topogen, TopoRouter, get_topogen

pytestmark = [pytest.mark.bgpd]

OPTION_LINE = " use-underlays-nexthop-weight"
BESTPATH_CMD = "show bgp vrf default bestpath json"
BGP_CMD = "configure terminal\nrouter bgp 65001\n{}"
MED_ON = "bgp always-compare-med\nbgp deterministic-med"
OPTION_OFF = "no use-underlays-nexthop-weight"
OPTION_ON = "use-underlays-nexthop-weight"


def build_topo(tgen):
    tgen.add_router("r1")
    switch = tgen.add_switch("s1")
    switch.add_link(tgen.gears["r1"])


def setup_module(mod):
    tgen = Topogen(build_topo, mod.__name__)
    tgen.start_topology()
    tgen.gears["r1"].load_frr_config(
        os.path.join(CWD, "r1/frr.conf"),
        [(TopoRouter.RD_ZEBRA, None), (TopoRouter.RD_BGP, None)],
    )
    tgen.start_router()


def teardown_module(mod):
    get_topogen().stop_topology()


def bgp_cmd(router, cmds):
    router.vtysh_cmd(BGP_CMD.format(cmds))


def reset_config(router):
    "Both MED options on, use-underlays-nexthop-weight off"
    bgp_cmd(router, OPTION_OFF)
    bgp_cmd(router, MED_ON)


def expect_med_options_on(router, msg):
    expected = {
        "default": {"bestPath": {"alwaysCompareMed": True, "deterministicMed": True}}
    }
    test_func = partial(topotest.router_json_cmp, router, BESTPATH_CMD, expected)
    _, result = topotest.run_and_expect(test_func, None, count=30, wait=1)
    assert result is None, msg


def option_line_shown(router):
    out = router.vtysh_cmd("show running-config bgpd")
    return OPTION_LINE in out.splitlines()


def expect_option_line(router, shown, msg):
    test_func = partial(option_line_shown, router)
    _, result = topotest.run_and_expect(test_func, shown, count=30, wait=1)
    assert result == shown, msg


def test_line_not_shown_when_not_configured():
    "MED options set, option never entered: the line is not in the config"
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    r1 = tgen.gears["r1"]

    expect_med_options_on(r1, "MED options not set on r1")
    expect_option_line(r1, False, "option line shown with only MED options set")


def test_no_form_keeps_med_options():
    "no use-underlays-nexthop-weight does not clear the MED options"
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    r1 = tgen.gears["r1"]

    reset_config(r1)
    bgp_cmd(r1, OPTION_OFF)

    expect_med_options_on(r1, "MED options cleared by the no form")


def test_configure_then_unconfigure():
    "The option shows its line, the no form removes it, MED options stay on"
    tgen = get_topogen()
    if tgen.routers_have_failure():
        pytest.skip(tgen.errors)

    r1 = tgen.gears["r1"]

    reset_config(r1)
    bgp_cmd(r1, OPTION_ON)
    expect_option_line(r1, True, "option line missing after configuring it")
    expect_med_options_on(r1, "MED options changed by the positive form")

    bgp_cmd(r1, OPTION_OFF)
    expect_option_line(r1, False, "option line still shown after the no form")
    expect_med_options_on(r1, "MED options cleared by the no form")


def test_memory_leak():
    "Run the memory leak test and report results."
    tgen = get_topogen()
    if not tgen.is_memleak_enabled():
        pytest.skip("Memory leak test/report is disabled")

    tgen.report_memory_leaks()


if __name__ == "__main__":
    args = ["-s"] + sys.argv[1:]
    sys.exit(pytest.main(args))
