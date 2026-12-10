module kb_crc_idx(input [11:0] ptr, input [11:0] step, output [7:0] idx, input dbg_in);
  assign idx = ptr + step;
endmodule
