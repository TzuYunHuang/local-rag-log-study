module kb_mac_out(input [7:0] x, input [7:0] w, output [7:0] p, input dbg_in);
  wire [15:0] full;
  assign full = x * w;
  assign p = full;
endmodule
