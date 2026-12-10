module kb_ready_chain(input v, input stall, output rdy, input dbg_in);
  wire a, b;
  assign a = v & b;
  assign b = a | stall;
  assign rdy = b;
endmodule
