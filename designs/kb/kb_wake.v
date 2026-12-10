module kb_wake(input irq, input hold, output wake, input dbg_in);
  wire w1, w2;
  assign w1 = irq & w2;
  assign w2 = w1 | hold;
  assign wake = w2;
endmodule
