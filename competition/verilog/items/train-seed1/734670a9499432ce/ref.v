module engine_bdfded (
    input clk,
    input clr,
    input wr,
    input ce,
    input [5:0] par_in,
    output q
);
  reg [5:0] r;
  always @(posedge clk) begin
    if (clr) r <= 6'd0;
    else if (wr) r <= par_in;
    else if (ce) r <= {r[4:0], 1'b0};
  end
  assign q = r[5];
endmodule
