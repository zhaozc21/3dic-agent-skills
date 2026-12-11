# Run the native detailed-route, OpenRCX and OpenSTA checkpoint checks.
# TIMING_LIBS contains one Liberty path per line. Paths and output are separate
# from the historical design. Candidate stage scripts may prepare a fresh ODB.
set output $::env(TIMING_OUT)
set stream [open $::env(TIMING_LIBS) r]
while {[gets $stream lib] >= 0} {
    if {$lib ne ""} { read_liberty $lib }
}
close $stream

if {[info exists ::env(TIMING_DEF)]} {
    set stream [open $::env(TIMING_LEFS) r]
    while {[gets $stream lef] >= 0} {
        if {$lef ne ""} { read_lef $lef }
    }
    close $stream
    read_def $::env(TIMING_DEF)
} else {
    read_db $::env(TIMING_DB)
}
read_sdc $::env(TIMING_SDC)
set_thread_count $::env(TIMING_THREADS)

if {[info exists ::env(TIMING_MOVES)]} {
    set timing_judge_dir [file dirname [info script]]
    if {[info exists ::env(TIMING_JUDGE_DIR)]} { set timing_judge_dir $::env(TIMING_JUDGE_DIR) }
    source [file join $timing_judge_dir prepare_contact_eco.tcl]
    prepare_contact_eco $::env(TIMING_GUIDES) $::env(TIMING_MOVES) $output
} elseif {[info exists ::env(TIMING_DEF)] && ![info exists ::env(TIMING_DEF_ROUTED)]} {
    set_propagated_clock [all_clocks]
    set_routing_layers -signal $::env(TIMING_SIGNAL_LAYERS)
    pin_access
    global_route -guide_file $output/route.guide -allow_congestion -congestion_iterations 20
    if {[info exists ::env(TIMING_DRT_LAYERS)]} { set_routing_layers -signal $::env(TIMING_DRT_LAYERS) }
    detailed_route -output_drc $output/detailed-route.drc -no_pin_access \
        -droute_end_iter $::env(TIMING_ROUTE_ITERATIONS) -or_seed 42
    write_db $output/routed.odb
    write_verilog $output/routed.v
} elseif {[info exists ::env(TIMING_GUIDES)]} {
    read_guides $::env(TIMING_GUIDES)
    detailed_route -output_drc $output/detailed-route.drc \
        -droute_end_iter $::env(TIMING_ROUTE_ITERATIONS) -or_seed 42
    write_db $output/routed.odb
}

if {[info exists ::env(TIMING_DEF_ROUTED)] &&
    (![info exists ::env(TIMING_PROPAGATE_CLOCK)] || $::env(TIMING_PROPAGATE_CLOCK) eq "1")} {
    set_propagated_clock [all_clocks]
}
if {[info exists ::env(TIMING_RCX_RULES)]} {
    define_process_corner -ext_model_index 0 X
    extract_parasitics -ext_model_file $::env(TIMING_RCX_RULES)
    write_spef $output/routed.spef
    read_spef $output/routed.spef
} else {
    read_spef $::env(TIMING_SPEF)
}

report_units
puts "TIMING_DESIGN_ROUTED [design_is_routed]"
report_worst_slack -max -digits 9
report_worst_slack -min -digits 9
report_tns -max -digits 9
report_tns -min -digits 9
report_checks -path_delay max -group_path_count 180 \
    -unique_paths_to_endpoint -format json > $output/setup-paths.json
report_checks -path_delay min -group_path_count 50 \
    -unique_paths_to_endpoint -format json > $output/hold-paths.json
check_setup -verbose > $output/constraint-checks.txt
puts "TIMING_CHECKPOINT_COMPLETE"
