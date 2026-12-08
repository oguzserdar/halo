module path_5be0d3_tbl (
    input clk,
    input rst,
    input [2:0] x,
    output [2:0] y
);
  reg [2:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (rst) st <= 3'd0;
    else
      case (st)
        3'd0: case (x) 3'd0: st <= 3'd0; 3'd1: st <= 3'd0; 3'd2: st <= 3'd0; 3'd3: st <= 3'd0; 3'd4: st <= 3'd1; 3'd5: st <= 3'd1; 3'd6: st <= 3'd2; 3'd7: st <= 3'd2; endcase
        3'd1: case (x) 3'd0: st <= 3'd1; 3'd1: st <= 3'd0; 3'd2: st <= 3'd1; 3'd3: st <= 3'd0; 3'd4: st <= 3'd6; 3'd5: st <= 3'd1; 3'd6: st <= 3'd7; 3'd7: st <= 3'd2; endcase
        3'd2: case (x) 3'd0: st <= 3'd2; 3'd1: st <= 3'd3; 3'd2: st <= 3'd2; 3'd3: st <= 3'd3; 3'd4: st <= 3'd4; 3'd5: st <= 3'd1; 3'd6: st <= 3'd5; 3'd7: st <= 3'd2; endcase
        3'd3: case (x) 3'd0: st <= 3'd3; 3'd1: st <= 3'd3; 3'd2: st <= 3'd3; 3'd3: st <= 3'd3; 3'd4: st <= 3'd1; 3'd5: st <= 3'd1; 3'd6: st <= 3'd2; 3'd7: st <= 3'd2; endcase
        3'd4: case (x) 3'd0: st <= 3'd4; 3'd1: st <= 3'd1; 3'd2: st <= 3'd4; 3'd3: st <= 3'd1; 3'd4: st <= 3'd4; 3'd5: st <= 3'd1; 3'd6: st <= 3'd4; 3'd7: st <= 3'd1; endcase
        3'd5: case (x) 3'd0: st <= 3'd5; 3'd1: st <= 3'd2; 3'd2: st <= 3'd5; 3'd3: st <= 3'd2; 3'd4: st <= 3'd5; 3'd5: st <= 3'd2; 3'd6: st <= 3'd5; 3'd7: st <= 3'd2; endcase
        3'd6: case (x) 3'd0: st <= 3'd6; 3'd1: st <= 3'd1; 3'd2: st <= 3'd6; 3'd3: st <= 3'd1; 3'd4: st <= 3'd6; 3'd5: st <= 3'd1; 3'd6: st <= 3'd6; 3'd7: st <= 3'd1; endcase
        3'd7: case (x) 3'd0: st <= 3'd7; 3'd1: st <= 3'd2; 3'd2: st <= 3'd7; 3'd3: st <= 3'd2; 3'd4: st <= 3'd7; 3'd5: st <= 3'd2; 3'd6: st <= 3'd7; 3'd7: st <= 3'd2; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 3'd4;
      3'd1: o = 3'd6;
      3'd2: o = 3'd7;
      3'd3: o = 3'd5;
      3'd4: o = 3'd3;
      3'd5: o = 3'd3;
      3'd6: o = 3'd2;
      3'd7: o = 3'd2;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule

module path_5be0d3 (
    input clk,
    input rst,
    input iv,
    input id,
    input ordy,
    output irdy,
    output ov,
    output od
);
  wire [2:0] x_w = {iv, id, ordy};
  wire [2:0] y_w;
  path_5be0d3_tbl u_tbl (.clk(clk), .rst(rst), .x(x_w), .y(y_w));
  assign {irdy, ov, od} = y_w;
endmodule
