module kb_sat_flag(input [7:0] v, input en, output reg sat, input dbg_in);
  always @(*) if (en) sat = (v == 8'hFF);
endmodule
