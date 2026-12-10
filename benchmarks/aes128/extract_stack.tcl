# Independently reopen the assembled 3D DEF and create its final physical views.
set output $::env(AES_STACK_DIR)
set platform $::env(AES_TIER_PLATFORM)
set prefix $output/final
read_lef $platform/lef/NangateOpenCellLibrary.tech21.lef
read_lef $platform/lef_bottom/NangateOpenCellLibrary.macro.mod.bottom.lef
read_lef $platform/lef_upper/NangateOpenCellLibrary.macro.mod.upper.lef
read_liberty $platform/lib_bottom/NangateOpenCellLibrary_typical.bottom.lib
read_liberty $platform/lib_upper/NangateOpenCellLibrary_typical.upper.lib
read_def $prefix.def
read_sdc $prefix.sdc
set_propagated_clock [all_clocks]
if {![check_setup -verbose > $output/constraints.rpt]} {error "Unconstrained clock endpoints after stack merge"}
if {![design_is_routed -verbose]} {error "Incomplete signal routing after stack merge"}
write_db $prefix.odb
write_verilog $prefix.v
define_process_corner -ext_model_index 0 X
extract_parasitics -ext_model_file $platform/NangateOpenCellLibrary.tech.rcx_patterns.rules
write_spef $prefix.spef
read_spef $prefix.spef
report_worst_slack -max -digits 9
report_tns -max -digits 9
report_worst_slack -min -digits 9
report_tns -min -digits 9
report_checks -path_delay min_max -format full_clock_expanded -group_path_count 20 \
    -unique_paths_to_endpoint -digits 9 > $output/extracted-paths.rpt
exit
