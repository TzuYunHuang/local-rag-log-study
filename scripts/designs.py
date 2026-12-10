# Small Verilog designs with ONE injected fault each. (name, class, verilog)
# Every design also has a benign unused input (dbg_in) so the logs contain noise
# (when a module is missing, Verilator stops at that error and does not report it).
# Only Verilator is used: every class below produces its own Verilator warning or error.

TEST = [
 ("alu_dec", "latch_inferred", """module alu_dec(input [1:0] op, input [7:0] a, input dbg_in, output reg [7:0] y);
  always @(*) begin
    case (op)
      2'd0: y = a;
      2'd1: y = ~a;
      2'd2: y = a << 1;
    endcase
  end
endmodule
"""),
 ("prio_mux", "latch_inferred", """module prio_mux(input [3:0] req, input [7:0] d0, input [7:0] d1, input dbg_in, output reg [7:0] y);
  always @(*) begin
    if (req[0]) y = d0;
    else if (req[1]) y = d1;
  end
endmodule
"""),
 ("dma_ctrl", "undefined_module", """module dma_ctrl(input [7:0] data, input dbg_in, output [7:0] chk);
  crc_unit u_crc (.d(data), .c(chk));
endmodule
"""),
 ("pll_wrap", "undefined_module", """module pll_wrap(input clk_in, input dbg_in, output clk_out);
  pll_core u_pll (.ref_clk(clk_in), .out_clk(clk_out));
endmodule
"""),
 ("acc_sum", "width_mismatch", """module acc_sum(input [7:0] a, input [7:0] b, input dbg_in, output reg [3:0] sum);
  always @(*) sum = a + b;
endmodule
"""),
 ("addr_gen", "width_mismatch", """module addr_gen(input [15:0] base, input [15:0] off, input dbg_in, output [9:0] addr);
  assign addr = base + off;
endmodule
"""),
 ("top_core", "port_mismatch", """module adder8(input [7:0] a, input [7:0] b, input cin, output [7:0] s);
  assign s = a + b + {7'b0, cin};
endmodule
module top_core(input [7:0] x, input [7:0] y, input dbg_in, output [7:0] z);
  adder8 u_add (.a(x), .b(y), .s(z));
endmodule
"""),
 ("uart_wrap", "port_mismatch", """module baud_gen(input clk, input rst_n, input en, output tick);
  reg [3:0] c;
  always @(posedge clk or negedge rst_n) if (!rst_n) c <= 0; else if (en) c <= c + 1;
  assign tick = &c;
endmodule
module uart_wrap(input clk, input rst_n, input dbg_in, output tick_o);
  baud_gen u_baud (.clk(clk), .rst_n(rst_n), .tick(tick_o));
endmodule
"""),
 ("handshake_fsm", "comb_loop", """module handshake_fsm(input req, input hold, input dbg_in, output ack);
  wire grant, busy;
  assign grant = req & ~busy;
  assign busy  = grant | hold;
  assign ack   = grant;
endmodule
"""),
 ("clk_gate_ctl", "comb_loop", """module clk_gate_ctl(input en, input force_on, input dbg_in, output gclk_en);
  wire stable, pre;
  assign pre = en & stable;
  assign stable = pre | force_on;
  assign gclk_en = stable;
endmodule
"""),
]

KB = [
 # ---- latch_inferred
 ("kb_decoder", "latch_inferred", """module kb_decoder(input [1:0] sel, output reg [3:0] onehot, input dbg_in);
  always @(*) begin
    case (sel)
      2'd0: onehot = 4'b0001;
      2'd1: onehot = 4'b0010;
      2'd2: onehot = 4'b0100;
    endcase
  end
endmodule
""", "case statement covers 3 of 4 selector values in a combinational block, so the output holds its old value for the missing one"),
 ("kb_state_next", "latch_inferred", """module kb_state_next(input [1:0] st, input go, output reg [1:0] nx, input dbg_in);
  always @(*) begin
    if (st == 2'd0 && go) nx = 2'd1;
    else if (st == 2'd1) nx = 2'd2;
  end
endmodule
""", "if / else-if chain in a combinational block has no final else, so the next-state signal is not assigned on every path"),
 ("kb_sat_flag", "latch_inferred", """module kb_sat_flag(input [7:0] v, input en, output reg sat, input dbg_in);
  always @(*) if (en) sat = (v == 8'hFF);
endmodule
""", "output is assigned only when enable is high in a combinational block, so a latch holds it when enable is low"),
 # ---- width_mismatch
 ("kb_crc_idx", "width_mismatch", """module kb_crc_idx(input [11:0] ptr, input [11:0] step, output [7:0] idx, input dbg_in);
  assign idx = ptr + step;
endmodule
""", "a 12-bit sum is assigned to an 8-bit index, so the upper bits are silently dropped"),
 ("kb_mac_out", "width_mismatch", """module kb_mac_out(input [7:0] x, input [7:0] w, output [7:0] p, input dbg_in);
  wire [15:0] full;
  assign full = x * w;
  assign p = full;
endmodule
""", "a product of two 8-bit values is stored in an 8-bit result, so the high half is truncated"),
 ("kb_thresh", "width_mismatch", """module kb_thresh(input [9:0] level, output [4:0] code, input dbg_in);
  assign code = level;
endmodule
""", "a 10-bit signal is connected straight to a 5-bit output without choosing which bits to keep"),
 # ---- port_mismatch
 ("kb_top_a", "port_mismatch", """module kb_cmp(input [3:0] a, input [3:0] b, input en, output eq);
  assign eq = en & (a == b);
endmodule
module kb_top_a(input [3:0] p, input [3:0] q, output r, input dbg_in);
  kb_cmp u_cmp (.a(p), .b(q), .eq(r));
endmodule
""", "an instance leaves a submodule input (en) unconnected, so the port is missing from the instantiation"),
 ("kb_top_b", "port_mismatch", """module kb_fifo(input clk, input push, input pop, output full, output empty);
  assign full = push & ~pop;
  assign empty = pop & ~push;
endmodule
module kb_top_b(input clk, input w, input rd, output f, input dbg_in);
  kb_fifo u_fifo (.clk(clk), .push(w), .full(f));
endmodule
""", "a FIFO instance is connected by name but pop and empty are left out of the port list"),
 ("kb_top_c", "port_mismatch", """module kb_mux2(input s, input a, input b, output y);
  assign y = s ? a : b;
endmodule
module kb_top_c(input sel, input i0, input i1, output o, input dbg_in);
  kb_mux2 u_mux (.s(sel), .a(i0), .y(o));
endmodule
""", "a mux instance omits one data input from its named port list"),
 # ---- comb_loop
 ("kb_arb", "comb_loop", """module kb_arb(input r0, input r1, output g0, input dbg_in);
  wire t0, t1;
  assign t0 = r0 & ~t1;
  assign t1 = r1 | t0;
  assign g0 = t0;
endmodule
""", "two combinational signals depend on each other, forming a feedback path with no register in it"),
 ("kb_ready_chain", "comb_loop", """module kb_ready_chain(input v, input stall, output rdy, input dbg_in);
  wire a, b;
  assign a = v & b;
  assign b = a | stall;
  assign rdy = b;
endmodule
""", "the ready signal feeds back into the logic that produces it combinationally"),
 ("kb_wake", "comb_loop", """module kb_wake(input irq, input hold, output wake, input dbg_in);
  wire w1, w2;
  assign w1 = irq & w2;
  assign w2 = w1 | hold;
  assign wake = w2;
endmodule
""", "wake logic loops back on itself through two assigns"),
 # ---- undefined_module
 ("kb_undef_a", "undefined_module", """module kb_undef_a(input p, output r, input dbg_in);
  vendor_buf u0 (.a(p), .y(r));
endmodule
""", "the design instantiates a vendor cell whose module definition was not included in the file list"),
 ("kb_undef_b", "undefined_module", """module kb_undef_b(input p, output r, input dbg_in);
  sync_cell u0 (.d(p), .q(r));
endmodule
""", "a synchronizer module is instantiated but its source file is missing from the compile list"),
 ("kb_undef_c", "undefined_module", """module kb_undef_c(input [3:0] ad, output [7:0] q, input dbg_in);
  ram_macro u_ram (.addr(ad), .dout(q));
endmodule
""", "a memory macro is instantiated but its model file was never added to the compile list"),
 # ---- distractor classes (never the answer for the test set)
 ("kb_blk_a", "blocking_in_seq", """module kb_blk_a(input clk, input [3:0] d, output reg [3:0] q, input dbg_in);
  always @(posedge clk) q = d;
endmodule
""", "blocking assignment used inside a clocked always block"),
 ("kb_blk_b", "blocking_in_seq", """module kb_blk_b(input clk, input a, output reg y, input dbg_in);
  reg t;
  always @(posedge clk) begin t = a; y = t; end
endmodule
""", "blocking assignments used for registers in a clocked process"),
 ("kb_unused_a", "unused_signal", """module kb_unused_a(input [7:0] d, output [3:0] q, input dbg_in);
  assign q = d[3:0];
endmodule
""", "only the low nibble of an input bus is used; the unused upper bits are reported but are harmless"),
 ("kb_unused_b", "unused_signal", """module kb_unused_b(input a, input b, output y, input dbg_in);
  wire spare;
  assign spare = a ^ b;
  assign y = a;
endmodule
""", "a spare wire and an input are never used; reported as informational"),
]

ROOT_CAUSES = ["latch_inferred", "width_mismatch", "port_mismatch",
               "comb_loop", "undefined_module", "blocking_in_seq", "unused_signal"]

# fix options per class (ids). TEAM_FIX is the (invented) team convention.
FIX_OPTIONS = {
 "latch_inferred":   {"add_else_branch": "add an else / default branch to every if and case",
                      "default_at_top": "assign a default value to the signal at the top of the block, before the if / case",
                      "convert_to_sequential": "turn the block into a clocked process"},
 "width_mismatch":   {"truncate_with_slice": "keep only the needed low bits with an explicit bit-slice",
                      "widen_destination": "widen the destination signal to the full result width",
                      "add_lint_waiver": "add a lint waiver for the warning"},
 "port_mismatch":    {"tie_off_to_constant": "tie the missing port to a constant",
                      "connect_all_ports_by_name": "connect every port by name, including unused ones, with an explicit comment",
                      "remove_port_from_submodule": "delete the port from the submodule"},
 "comb_loop":        {"break_with_register": "break the feedback path with a register",
                      "add_delay_buffer": "insert a delay buffer in the loop",
                      "ignore_in_synthesis": "mark the loop as a false path and ignore it"},
 "undefined_module": {"add_file_to_filelist": "add the missing source file to the file list",
                      "stub_the_module": "write an empty stub module",
                      "remove_instance": "remove the instance"},
 "blocking_in_seq":  {"use_nonblocking": "use non-blocking assignments in clocked blocks",
                      "use_blocking": "keep blocking assignments",
                      "add_lint_waiver": "add a lint waiver for the warning"},
 "unused_signal":    {"prefix_unused": "rename intentionally unused signals with an unused_ prefix",
                      "delete_signal": "delete the signal",
                      "ignore": "ignore the warning"},
}
TEAM_FIX = {"latch_inferred": "default_at_top", "width_mismatch": "widen_destination", "port_mismatch": "connect_all_ports_by_name",
            "comb_loop": "break_with_register", "undefined_module": "add_file_to_filelist",
            "blocking_in_seq": "use_nonblocking", "unused_signal": "prefix_unused"}
TEAM_REASON = {
 "latch_inferred": "Team convention: put the default assignment at the top of the block so every path is covered; do not rely on a trailing else.",
 "width_mismatch": "Team convention: widen the destination to the full result width; do not silently slice.",
 "port_mismatch": "Team convention: connect every port by name, even unused ones, so a missing connection is always visible in review.",
 "comb_loop": "Team convention: any feedback path must pass through a register.",
 "undefined_module": "Team convention: fix the file list, never add stub modules.",
 "blocking_in_seq": "Team convention: clocked blocks use non-blocking assignments only.",
 "unused_signal": "Team convention: intentional unused signals carry an unused_ prefix so the warning can be filtered.",
}
