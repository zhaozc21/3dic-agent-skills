`timescale 1ns/1ps

module verify_aes;
    logic clk = 0;
    logic rst = 0;
    logic ld = 0;
    logic [127:0] key = 0;
    logic [127:0] text_in = 0;
    wire done;
    wire [127:0] text_out;

    aes_cipher_top dut(.clk(clk), .rst(rst), .ld(ld), .key(key),
                       .text_in(text_in), .done(done), .text_out(text_out));
`ifdef AES_RTL_MODEL
    // OpenCores RTL uses explicit 1 ns delays for behavioral simulation.
    always #5ns clk = ~clk;
`else
    always #435ps clk = ~clk;
`endif

    task automatic encrypt(
        input string label,
        input logic [127:0] supplied_key,
        input logic [127:0] plaintext,
        input logic [127:0] expected
    );
        int cycles;
        @(negedge clk);
        key = supplied_key;
        text_in = plaintext;
        ld = 1;
        @(negedge clk);
        ld = 0;

        cycles = 0;
        while (done !== 1'b1 && cycles < 16) begin
            @(negedge clk);
            cycles++;
        end
        if (done !== 1'b1 || cycles != 11 || text_out !== expected) begin
            $fatal(1, "%s failed at cycle %0d: expected=%032x actual=%032x",
                   label, cycles, expected, text_out);
        end
        $display("AES_CHECK %s PASS ciphertext=%032x waited_cycles=%0d", label, text_out, cycles);
        @(negedge clk);
        if (done !== 1'b0) $fatal(1, "done must be a one-cycle pulse");
    endtask

    initial begin
        $dumpfile("aes-workload.vcd");
        $dumpvars(0, dut);
        repeat (3) @(negedge clk);
        rst = 1;
        encrypt("incrementing", 128'h000102030405060708090a0b0c0d0e0f,
                128'h00112233445566778899aabbccddeeff, 128'h69c4e0d86a7b0430d8cdb78070b4c55a);
        encrypt("all_zero", 128'h00000000000000000000000000000000,
                128'h00000000000000000000000000000000, 128'h66e94bd4ef8a2c3b884cfa59ca342b2e);
        $finish;
    end
endmodule
