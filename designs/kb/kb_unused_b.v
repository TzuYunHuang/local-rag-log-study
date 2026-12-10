module kb_unused_b(input a, input b, output y, input dbg_in);
  wire spare;
  assign spare = a ^ b;
  assign y = a;
endmodule
