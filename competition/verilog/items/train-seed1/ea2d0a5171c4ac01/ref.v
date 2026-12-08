module logic_315004 (
    input clk,
    input srst_n,
    input enable,
    input bit_in,
    output reg [7:0] word
);
  always @(posedge clk) begin
    if (!srst_n) word <= 8'd0;
    else if (enable) word <= {word[6:0], bit_in};
  end
endmodule
