module cell_8f180b (
    input [11:0] a,
    output [8:0] y,
    output [4:0] m
);
  assign y = ($signed(a) / 12'sd14);
  assign m = ($signed(a) % 12'sd14);
endmodule
