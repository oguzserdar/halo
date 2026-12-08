module bin_to_thermo4 (
  input  [3:0] b,
  output [14:0] t
);
  genvar i;
  generate
    for (i = 0; i < 15; i = i + 1) begin : g
      assign t[i] = (b > i);
    end
  endgenerate
endmodule
