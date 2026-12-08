module block_3d1165 (
    input clk,
    input clr,
    input ce,
    input ser_in,
    output reg [7:0] par_out
);
  always @(posedge clk) begin
    if (clr) par_out <= 8'd0;
    else if (ce) par_out <= {par_out[6:0], ser_in};
  end
endmodule
