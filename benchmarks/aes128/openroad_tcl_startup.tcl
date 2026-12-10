if {[llength [info commands ::tcl::tm::UnknownHandler]] == 0} {
    source [file join [info library] init.tcl]
}
if {[catch {package require msgcat 1.6}]} {
    if {![info exists ::env(AES_MSGCAT_MODULE)]} {
        error "Provide Tcl msgcat 1.6 through Tcl's module path or AES_MSGCAT_MODULE"
    }
    source $::env(AES_MSGCAT_MODULE)
}
if {[info patchlevel] eq "9.0.2"} {
    # The embedded Tcl 9 build populates its timezone cache on first use.
    if {![info exists ::env(TCL_TZ)]} {set ::env(TCL_TZ) :UTC}
    catch {clock format 0 -format %Y}
    if {[clock format 0 -format %Y -timezone :UTC] ne "1970"} {
        error "Unable to initialize the OpenROAD diagnostic clock"
    }
}
source $::env(AES_OPENROAD_TCL_SCRIPT)
